"""
德州扑克 API 路由
提供 REST API 接口供前端调用
"""

from flask import Blueprint, request, jsonify
import os
import uuid
import time
from poker import Table
from persistence import store

# 创建蓝图
poker_bp = Blueprint('poker', __name__, url_prefix='/api')

# 无人连接的旧牌桌会自动删除；可通过环境变量调整，默认 6 小时。
TABLE_RETENTION_SECONDS = max(
    3600,
    int(os.environ.get("POKER_TABLE_RETENTION_SECONDS", 6 * 60 * 60)),
)

# 内存提供实时访问，SQLite 保存仍在进行的牌桌快照。
tables = store.load_all(max_age_seconds=TABLE_RETENTION_SECONDS)

# SocketIO 实例（由 app.py 注入）
_socketio = None

# 存储 WebSocket session_id 到 player_id 的映射
# 格式: {session_id: {'table_id': str, 'player_id': str}}
session_to_player = {}

# 修复E：存储 player_id 到 device_token 的映射（防止同一设备多个玩家登录）
# 格式: {player_id: device_token}
player_to_device = {}


def persist_table(table_id):
    table = tables.get(table_id)
    if table:
        store.save(table)


def set_socketio(socketio):
    """设置 SocketIO 实例"""
    global _socketio
    _socketio = socketio


def register_player_session(session_id, table_id, player_id):
    """注册玩家会话"""
    session_to_player[session_id] = {
        'table_id': table_id,
        'player_id': player_id
    }
    table = tables.get(table_id)
    if table:
        player = next((p for p in table.players if p.id == player_id), None)
        if player:
            player.connected = True
            player.disconnected_at = None
            table._touch()
            persist_table(table_id)


def unregister_player_session(session_id):
    """注销玩家会话"""
    if session_id in session_to_player:
        session = session_to_player.pop(session_id)
        table_id = session['table_id']
        player_id = session['player_id']
        still_connected = any(
            info['table_id'] == table_id and info['player_id'] == player_id
            for info in session_to_player.values()
        )
        if not still_connected:
            table = tables.get(table_id)
            if table:
                player = next((p for p in table.players if p.id == player_id), None)
                if player:
                    player.connected = False
                    player.disconnected_at = time.time()
                    persist_table(table_id)
        return session
    return None


def get_table_sessions(table_id):
    """获取指定牌桌的所有会话"""
    return {
        sid: info for sid, info in session_to_player.items()
        if info['table_id'] == table_id
    }


def broadcast_table_state(table_id, event_type='state_updated'):
    """
    向指定牌桌的所有客户端广播状态更新
    每个客户端收到的状态都包含自己的手牌信息

    Args:
        table_id: 牌桌 ID
        event_type: 事件类型描述
    """
    if not _socketio:
        return  # SocketIO 未初始化，跳过广播

    table = tables.get(table_id)
    if not table:
        return

    # 获取该牌桌的所有会话
    table_sessions = get_table_sessions(table_id)

    # 为每个会话发送个性化的状态
    for session_id, session_info in table_sessions.items():
        player_id = session_info['player_id']
        # 获取该玩家视角的状态（包含自己的手牌）
        state = table.get_state(viewer_player_id=player_id)

        _socketio.emit('table_state_updated', {
            'event_type': event_type,
            'table_id': table_id,
            'state': state
        }, room=session_id)

    print(f"[WebSocket] 广播状态更新到牌桌 {table_id}（{len(table_sessions)} 个会话）: {event_type}")


def cleanup_player_on_disconnect(player_id, table_id):
    """
    修复：玩家断线时清理状态
    1. 清除设备Token绑定
    2. 让玩家站起（保留筹码）
    3. 允许玩家重新加入

    Args:
        player_id: 玩家ID
        table_id: 牌桌ID
    """
    # A network interruption must not mutate the hand roster or forfeit a
    # player's seat. The server turn timer will check/fold if they do not
    # reconnect in time.
    table = tables.get(table_id)
    if not table:
        return
    player = next((p for p in table.players if p.id == player_id), None)
    if player:
        player.connected = False
        player.disconnected_at = time.time()
        persist_table(table_id)
        broadcast_table_state(table_id, event_type='player_disconnected')
        print(f"[Disconnect] 玩家 {player_id} 暂时离线，座位与牌局已保留")


def run_table_maintenance(now=None):
    """Run game timers and delete abandoned tables after the retention window."""
    now = time.time() if now is None else now
    for table_id, table in list(tables.items()):
        try:
            has_live_session = bool(get_table_sessions(table_id))
            all_disconnected = all(not player.connected for player in table.players)
            last_activity = getattr(table, 'last_activity_at', now)
            if (
                not has_live_session
                and all_disconnected
                and now - last_activity >= TABLE_RETENTION_SECONDS
            ):
                tables.pop(table_id, None)
                store.delete(table_id)
                for player in table.players:
                    player_to_device.pop(player.id, None)
                print(f"[Maintenance] 已清理过期牌桌 {table_id}")
                continue

            event_type = table.check_automation()
            if event_type:
                if not table.players:
                    tables.pop(table_id, None)
                    store.delete(table_id)
                else:
                    persist_table(table_id)
                    broadcast_table_state(table_id, event_type=event_type)
        except Exception as exc:
            print(f"[Maintenance] 牌桌 {table_id} 自动维护失败: {exc}")


def find_active_player_by_device_token(device_token):
    """
    根据 device_token 查找仍在牌桌中的玩家
    :return: (table_id, player) 或 (None, None)
    """
    if not device_token:
        return None, None

    existing_player_id = None
    for pid, token in player_to_device.items():
        if token == device_token:
            existing_player_id = pid
            break

    if not existing_player_id:
        return None, None

    for tid, table in tables.items():
        for p in table.players:
            if p.id == existing_player_id:
                return tid, p

    # 清理陈旧映射
    if existing_player_id in player_to_device:
        del player_to_device[existing_player_id]
    return None, None


@poker_bp.route('/tables', methods=['POST'])
def create_table():
    """
    创建新牌桌

    请求体（JSON）:
    {
        "max_players": 9,      # 可选，默认 9
        "small_blind": 10,     # 可选，默认 10
        "big_blind": 20        # 可选，默认 20
    }

    响应:
    {
        "success": true,
        "table_id": "uuid-string",
        "table": {
            "table_id": "...",
            "max_players": 9,
            "small_blind": 10,
            "big_blind": 20,
            ...
        }
    }
    """
    data = request.get_json() or {}

    # 获取参数，使用默认值
    try:
        max_players = int(data.get('max_players', 9))
        small_blind = int(data.get('small_blind', 10))
        big_blind = int(data.get('big_blind', 20))
        min_buyin = int(data.get('min_buyin', big_blind * 20))
    except (TypeError, ValueError):
        return jsonify({
            'success': False,
            'error': '牌桌人数和盲注必须是整数'
        }), 400

    # 验证参数
    if max_players < 2 or max_players > 10:
        return jsonify({
            'success': False,
            'error': '最大玩家数必须在 2-10 之间'
        }), 400

    if small_blind <= 0 or big_blind <= 0:
        return jsonify({
            'success': False,
            'error': '盲注必须大于 0'
        }), 400

    if big_blind <= small_blind:
        return jsonify({
            'success': False,
            'error': '大盲必须大于小盲'
        }), 400
    if min_buyin < big_blind:
        return jsonify({
            'success': False,
            'error': '最低买入不能低于大盲'
        }), 400

    # 创建新牌桌
    table_id = str(uuid.uuid4())
    table = Table(
        table_id, max_players, small_blind, big_blind,
        min_buyin=min_buyin, max_buyin=None, enable_time_bank=True,
    )
    tables[table_id] = table
    persist_table(table_id)

    return jsonify({
        'success': True,
        'table_id': table_id,
        'table': table.to_dict(),
        'message': '牌桌创建成功'
    }), 201


@poker_bp.route('/tables/<table_id>/join', methods=['POST'])
def join_table(table_id):
    """
    加入牌桌

    请求体（JSON）:
    {
        "name": "玩家名字",
        "chips": 1000         # 可选，默认 1000
    }

    响应:
    {
        "success": true,
        "player_id": "uuid-string",
        "player": {
            "id": "...",
            "name": "...",
            "chips": 1000,
            ...
        }
    }
    """
    # 检查牌桌是否存在
    table = tables.get(table_id)
    if not table:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404

    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({
            'success': False,
            'error': '请提供玩家名字'
        }), 400

    name = data['name']
    try:
        chips = int(data.get('chips', 1000))
    except (TypeError, ValueError):
        return jsonify({'success': False, 'error': '筹码必须是整数'}), 400
    device_token = data.get('device_token', '')  # 修复E：获取设备Token

    # 验证参数
    if not name or len(name.strip()) == 0:
        return jsonify({
            'success': False,
            'error': '玩家名字不能为空'
        }), 400

    # 需求2：允许 chips=0 加入（观察者模式）
    # chips > 0 时才需要检查最小值
    if chips > 0 and chips < table.big_blind:
        return jsonify({
            'success': False,
            'error': f'筹码不能少于大盲注（{table.big_blind}）'
        }), 400

    # 同设备只允许一个玩家；若是同一牌桌重进，直接恢复原玩家
    existing_table_id, existing_player = find_active_player_by_device_token(device_token)
    if existing_player:
        if existing_table_id == table_id:
            return jsonify({
                'success': True,
                'player_id': existing_player.id,
                'player': existing_player.to_dict(show_hand=True),
                'message': f'{existing_player.name} 已恢复到原牌桌',
                'restored': True
            }), 200

        return jsonify({
            'success': False,
            'error': '该设备已有进行中的牌局，已为你保留原房间。',
            'existing_table_id': existing_table_id,
            'existing_player_id': existing_player.id
        }), 409

    # If local browser storage was cleared, the device token changes. Let a
    # disconnected host reclaim the original identity by the exact table name
    # instead of creating a second, non-host player that cannot restart play.
    host = table._player_by_id(table.host_player_id) if table.host_player_id else None
    if (
        host
        and not host.connected
        and not host.remove_after_hand
        and host.name.casefold() == name.strip().casefold()
    ):
        if device_token:
            player_to_device[host.id] = device_token
        host.disconnected_at = None
        table._touch()
        persist_table(table_id)
        return jsonify({
            'success': True,
            'player_id': host.id,
            'player': host.to_dict(show_hand=True),
            'message': f'{host.name} 已恢复房主身份',
            'restored': True,
            'restored_host': True,
        }), 200

    if table.locked:
        return jsonify({'success': False, 'error': '牌桌已锁定，暂不接受新玩家'}), 423

    try:
        # 添加玩家
        player = table.add_player(name, chips)

        # 修复E：记录 player_id 到 device_token 的映射
        if device_token:
            player_to_device[player.id] = device_token
        persist_table(table_id)

        # 广播状态更新
        broadcast_table_state(table_id, event_type='player_joined')

        return jsonify({
            'success': True,
            'player_id': player.id,
            'player': player.to_dict(show_hand=True),
            'message': f'{name} 加入牌桌成功'
        }), 201

    except ValueError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@poker_bp.route('/tables/<table_id>/start-hand', methods=['POST'])
def start_hand(table_id):
    """
    开始新一局

    响应:
    {
        "success": true,
        "hand_number": 1,
        "message": "第 1 局开始"
    }
    """
    # 检查牌桌是否存在
    table = tables.get(table_id)
    if not table:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404
    data = request.get_json() or {}
    viewer_player_id = data.get('player_id')
    if not table.can_player_start_hand(viewer_player_id):
        return jsonify({
            'success': False,
            'error': '只有房主可以开始新局；房主筹码清空或离席后，由仍在座的玩家继续开局'
        }), 403

    try:
        # 开始新一局
        table.start_new_hand()
        persist_table(table_id)

        # 广播状态更新
        broadcast_table_state(table_id, event_type='hand_started')

        # 从请求中取 player_id，让发起者也能看到自己的手牌
        return jsonify({
            'success': True,
            'hand_number': table.hand_number,
            'message': f'第 {table.hand_number} 局开始',
            'state': table.get_state(viewer_player_id=viewer_player_id)
        })

    except ValueError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@poker_bp.route('/tables/<table_id>/action', methods=['POST'])
def player_action(table_id):
    """
    玩家行动

    请求体（JSON）:
    {
        "player_id": "uuid-string",
        "action": "fold|check|call|raise|all_in",
        "amount": 100           # 仅对 raise 有效
    }

    响应:
    {
        "success": true,
        "action": "call",
        "player": "玩家名字",
        "amount": 20,
        "state": { ... }        # 更新后的牌桌状态
    }
    """
    # 检查牌桌是否存在
    table = tables.get(table_id)
    if not table:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404

    data = request.get_json()
    if not data:
        return jsonify({
            'success': False,
            'error': '请提供行动信息'
        }), 400

    player_id = data.get('player_id')
    action = data.get('action')
    amount = data.get('amount', 0)

    # 验证参数
    if not player_id:
        return jsonify({
            'success': False,
            'error': '请提供玩家 ID'
        }), 400

    if not action:
        return jsonify({
            'success': False,
            'error': '请提供行动类型'
        }), 400

    valid_actions = ['fold', 'check', 'call', 'raise', 'all_in']
    if action not in valid_actions:
        return jsonify({
            'success': False,
            'error': f'无效的行动类型，必须是: {", ".join(valid_actions)}'
        }), 400

    # 处理玩家行动
    result = table.process_action(player_id, action, amount)

    if not result.get('success'):
        return jsonify(result), 400

    # 添加更新后的牌桌状态
    result['state'] = table.get_state(viewer_player_id=player_id)
    persist_table(table_id)

    # 广播状态更新
    broadcast_table_state(table_id, event_type=f'player_action_{action}')

    return jsonify(result)


@poker_bp.route('/tables/<table_id>/state', methods=['GET'])
def get_table_state(table_id):
    """
    获取牌桌状态

    查询参数:
    - player_id: 可选，用于查看自己的手牌

    响应:
    {
        "success": true,
        "state": {
            "table_id": "...",
            "hand_number": 1,
            "stage": "preflop",
            "pot": 30,
            "current_bet": 20,
            "community_cards": [...],
            "players": [...],
            "current_player": {...},
            ...
        }
    }
    """
    # 检查牌桌是否存在
    table = tables.get(table_id)
    if not table:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404

    # 获取查询参数中的 player_id
    player_id = request.args.get('player_id')

    state = table.get_state(viewer_player_id=player_id)

    return jsonify({
        'success': True,
        'state': state
    })


@poker_bp.route('/tables', methods=['GET'])
def list_tables():
    """
    列出所有牌桌

    响应:
    {
        "success": true,
        "count": 3,
        "tables": [...]
    }
    """
    tables_list = [table.to_dict() for table in tables.values()]

    return jsonify({
        'success': True,
        'count': len(tables_list),
        'tables': tables_list
    })


@poker_bp.route('/tables/<table_id>/history', methods=['GET'])
def get_hand_history(table_id):
    """Return the most recent completed hands for the table ledger."""
    table = tables.get(table_id)
    if not table:
        return jsonify({'success': False, 'error': '牌桌不存在'}), 404
    try:
        limit = max(1, min(int(request.args.get('limit', 50)), 100))
    except ValueError:
        return jsonify({'success': False, 'error': 'limit 必须是整数'}), 400
    return jsonify({
        'success': True,
        'count': min(limit, len(table.hand_history)),
        'hands': table.hand_history[-limit:]
    })


@poker_bp.route('/tables/<table_id>', methods=['DELETE'])
def delete_table(table_id):
    """
    删除牌桌（仅用于测试）

    响应:
    {
        "success": true,
        "message": "牌桌已删除"
    }
    """
    if table_id not in tables:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404

    table = tables[table_id]
    data = request.get_json(silent=True) or {}
    player_id = data.get('player_id') or request.args.get('player_id')
    if table.host_player_id and player_id != table.host_player_id:
        return jsonify({'success': False, 'error': '只有房主可以结束牌桌'}), 403
    del tables[table_id]
    store.delete(table_id)
    for pid in [p.id for p in table.players]:
        player_to_device.pop(pid, None)

    return jsonify({
        'success': True,
        'message': '牌桌已删除'
    })


@poker_bp.route('/tables/<table_id>/players/<player_id>/buyin', methods=['POST'])
def player_buyin(table_id, player_id):
    """
    玩家买入筹码

    请求体（JSON）:
    {
        "amount": 1000  # 买入金额
    }

    响应:
    {
        "success": true,
        "player_id": "uuid-string",
        "new_chips": 2000,  # 买入后的总筹码
        "message": "买入成功"
    }
    """
    # 检查牌桌是否存在
    table = tables.get(table_id)
    if not table:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404

    data = request.get_json()
    if not data or 'amount' not in data:
        return jsonify({
            'success': False,
            'error': '请提供买入金额'
        }), 400

    try:
        amount = int(data['amount'])
    except (TypeError, ValueError):
        return jsonify({
            'success': False,
            'error': '买入金额必须是整数'
        }), 400

    # 验证金额
    if amount <= 0:
        return jsonify({
            'success': False,
            'error': '买入金额必须大于 0'
        }), 400

    # 查找玩家
    player = None
    for p in table.players:
        if p.id == player_id:
            player = p
            break

    if not player:
        return jsonify({
            'success': False,
            'error': '玩家不在此牌桌'
        }), 404

    try:
        new_chips = table.buy_in(player_id, amount)
    except (TypeError, ValueError) as exc:
        return jsonify({
            'success': False,
            'error': str(exc)
        }), 400
    persist_table(table_id)

    # 广播状态更新
    broadcast_table_state(table_id, event_type='player_buyin')

    return jsonify({
        'success': True,
        'player_id': player_id,
        'new_chips': new_chips,
        'message': f'买入 {amount} 筹码成功'
    })


@poker_bp.route('/tables/<table_id>/sit', methods=['POST'])
def sit_at_table(table_id):
    """
    玩家坐下到指定座位（修复D：必须先买入）

    请求体（JSON）:
    {
        "player_id": "uuid-string",
        "seat_index": 0,  # 座位索引 (0-8)
        "buyin_amount": 1000  # 买入金额（必须）
    }

    响应:
    {
        "success": true,
        "message": "成功坐下到座位 0，买入 1000 筹码"
    }
    """
    # 检查牌桌是否存在
    table = tables.get(table_id)
    if not table:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404

    data = request.get_json()
    if not data or 'player_id' not in data or 'seat_index' not in data:
        return jsonify({
            'success': False,
            'error': '请提供 player_id 和 seat_index'
        }), 400

    player_id = data['player_id']
    seat_index = data['seat_index']
    try:
        seat_index = int(seat_index)
        buyin_amount = int(data.get('buyin_amount', 0))
    except (TypeError, ValueError):
        return jsonify({
            'success': False,
            'error': '座位和买入金额必须是整数'
        }), 400

    if buyin_amount < 0:
        return jsonify({
            'success': False,
            'error': '买入金额不能为负数'
        }), 400

    try:
        # 查找玩家
        player = None
        for p in table.players:
            if p.id == player_id:
                player = p
                break

        if not player:
            return jsonify({
                'success': False,
                'error': '玩家不存在'
            }), 404

        # 修复问题2：禁止换座位 - 玩家已经坐下则不能再坐其他位置
        if player.seat_index >= 0 and player.seat_index != seat_index:
            return jsonify({
                'success': False,
                'error': f'你已经坐在座位 {player.seat_index}，不能换座位。请先站起来。'
            }), 400

        # 如果玩家已经坐在这个位置，只允许追加买入（不重复坐下）
        if player.seat_index == seat_index:
            return jsonify({
                'success': False,
                'error': '你已经坐在这个座位上了'
            }), 400

        if player.chips + buyin_amount < table.min_buyin:
            return jsonify({
                'success': False,
                'error': f'入座最低买入为 {table.min_buyin}'
            }), 400
        if buyin_amount:
            table.buy_in(player_id, int(buyin_amount))

        # 再坐下
        table.sit_player(player_id, seat_index)
        persist_table(table_id)

        # 广播状态更新
        broadcast_table_state(table_id, event_type='player_sat')

        return jsonify({
            'success': True,
            'message': f'成功坐下到座位 {seat_index}，买入 {buyin_amount} 筹码',
            'chips': player.chips
        })

    except ValueError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@poker_bp.route('/tables/<table_id>/stand', methods=['POST'])
def stand_from_table(table_id):
    """
    玩家站起（离开座位）

    请求体（JSON）:
    {
        "player_id": "uuid-string"
    }

    响应:
    {
        "success": true,
        "message": "成功离开座位"
    }
    """
    # 检查牌桌是否存在
    table = tables.get(table_id)
    if not table:
        return jsonify({
            'success': False,
            'error': '牌桌不存在'
        }), 404

    data = request.get_json()
    if not data or 'player_id' not in data:
        return jsonify({
            'success': False,
            'error': '请提供 player_id'
        }), 400


@poker_bp.route('/tables/<table_id>/leave', methods=['POST'])
def leave_table_completely(table_id):
    """Remove a player and release the device so the lobby does not redirect back."""
    table = tables.get(table_id)
    if not table:
        return jsonify({'success': True, 'message': '已离开牌桌'})
    data = request.get_json() or {}
    player_id = data.get('player_id')
    if not player_id:
        return jsonify({'success': False, 'error': '请提供 player_id'}), 400
    try:
        table.leave_table(player_id)
    except ValueError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400

    player_to_device.pop(player_id, None)
    for session_id, info in list(session_to_player.items()):
        if info['table_id'] == table_id and info['player_id'] == player_id:
            session_to_player.pop(session_id, None)

    if not table.players:
        tables.pop(table_id, None)
        store.delete(table_id)
    else:
        persist_table(table_id)
        broadcast_table_state(table_id, event_type='player_left_table')
    return jsonify({'success': True, 'message': '已完全离开牌桌'})

    player_id = data['player_id']

    try:
        # 站起
        table.stand_player(player_id)
        persist_table(table_id)

        # 广播状态更新
        broadcast_table_state(table_id, event_type='player_stood')

        return jsonify({
            'success': True,
            'message': '成功离开座位'
        })

    except ValueError as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 400


@poker_bp.route('/tables/<table_id>/player/<player_id>/disconnect', methods=['POST'])
def player_disconnect(table_id, player_id):
    """
    修复：玩家断线/关闭页面时调用
    清除玩家状态，允许重新加入

    请求体（JSON）:
    {
        "player_id": "uuid-string",
        "table_id": "uuid-string"
    }

    响应:
    {
        "success": true,
        "message": "玩家状态已清理"
    }
    """
    print(f"[Disconnect API] 收到断线请求: player_id={player_id}, table_id={table_id}")

    # 执行清理
    cleanup_player_on_disconnect(player_id, table_id)

    return jsonify({
        'success': True,
        'message': '玩家状态已清理，可以重新加入'
    })


@poker_bp.route('/tables/<table_id>/sit-out', methods=['POST'])
def set_player_sit_out(table_id):
    table = tables.get(table_id)
    if not table:
        return jsonify({'success': False, 'error': '牌桌不存在'}), 404
    data = request.get_json() or {}
    try:
        table.set_sit_out(
            data.get('player_id'),
            bool(data.get('sitting_out', True)),
            bool(data.get('wait_for_big_blind', False)),
        )
        persist_table(table_id)
        broadcast_table_state(table_id, event_type='player_sit_out_changed')
        return jsonify({
            'success': True,
            'state': table.get_state(viewer_player_id=data.get('player_id')),
        })
    except ValueError as exc:
        return jsonify({'success': False, 'error': str(exc)}), 400


@poker_bp.route('/tables/<table_id>/auto-rebuy', methods=['POST'])
def set_auto_rebuy(table_id):
    return jsonify({
        'success': False,
        'error': '自动补充筹码已停用，请联系房主调整筹码',
    }), 410


@poker_bp.route('/tables/<table_id>/host-control', methods=['POST'])
def host_control(table_id):
    table = tables.get(table_id)
    if not table:
        return jsonify({'success': False, 'error': '牌桌不存在'}), 404
    data = request.get_json() or {}
    try:
        table.host_control(
            data.get('player_id'),
            data.get('action', ''),
            target_player_id=data.get('target_player_id'),
            chips=data.get('chips'),
            enabled=data.get('enabled'),
        )
        if data.get('action') == 'kick':
            player_to_device.pop(data.get('target_player_id'), None)
        persist_table(table_id)
        broadcast_table_state(table_id, event_type=f"host_{data.get('action')}")
        return jsonify({
            'success': True,
            'state': table.get_state(viewer_player_id=data.get('player_id')),
        })
    except (TypeError, ValueError) as exc:
        status = 403 if '只有房主' in str(exc) else 400
        return jsonify({'success': False, 'error': str(exc)}), status
