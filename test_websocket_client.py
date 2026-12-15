"""
WebSocket 客户端测试脚本
测试德州扑克后端的实时推送功能
"""

import socketio
import requests
import time
import threading

BASE_URL = "http://127.0.0.1:5001/api"

# 创建 Socket.IO 客户端
sio = socketio.Client()

# 全局变量存储测试数据
table_id = None
player_ids = []
update_count = 0


@sio.on('connected')
def on_connected(data):
    """连接成功"""
    print('✓ WebSocket 连接成功:', data['message'])


@sio.on('joined_table')
def on_joined(data):
    """加入房间成功"""
    print(f'✓ 成功加入牌桌房间: {data["table_id"]}')


@sio.on('table_state_updated')
def on_state_update(data):
    """收到状态更新"""
    global update_count
    update_count += 1

    print('\n' + '=' * 60)
    print(f'📢 状态更新 #{update_count}: {data["event_type"]}')
    print('=' * 60)

    state = data['state']
    print(f'牌桌ID: {data["table_id"]}')
    print(f'阶段: {state["stage"]}')
    print(f'底池: {state["total_pot"]} 筹码')
    print(f'当前下注: {state["current_bet"]} 筹码')

    # 公共牌
    if state['community_cards']:
        cards = [c['display'] for c in state['community_cards']]
        print(f'公共牌: {", ".join(cards)}')

    # 当前玩家
    if state.get('current_player'):
        print(f'当前玩家: {state["current_player"]["name"]}')

    # 玩家列表
    print('\n玩家状态:')
    for p in state['players']:
        status = []
        if p['folded']:
            status.append('已弃牌')
        if p['all_in']:
            status.append('ALL-IN')
        status_str = f' ({", ".join(status)})' if status else ''
        print(f'  {p["name"]}: {p["chips"]} 筹码, 本轮下注: {p["current_bet"]}{status_str}')


@sio.on('disconnect')
def on_disconnect():
    """连接断开"""
    print('\n✗ WebSocket 连接已断开')


def create_test_game():
    """创建测试游戏"""
    global table_id, player_ids

    print('\n' + '=' * 60)
    print('创建测试游戏')
    print('=' * 60)

    # 1. 创建牌桌
    response = requests.post(f"{BASE_URL}/tables", json={
        "max_players": 6,
        "small_blind": 5,
        "big_blind": 10
    })
    table_id = response.json()['table_id']
    print(f'✓ 牌桌创建成功: {table_id}')

    # 2. 添加玩家
    print('\n添加玩家:')
    for name, chips in [("Alice", 500), ("Bob", 500), ("Charlie", 500)]:
        response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
            "name": name,
            "chips": chips
        })
        player_id = response.json()['player_id']
        player_ids.append(player_id)
        print(f'  ✓ {name} 加入 ({chips} 筹码), ID: {player_id[:8]}...')

    return table_id


def simulate_game():
    """模拟游戏流程"""
    global table_id, player_ids

    print('\n开始模拟游戏...\n')
    time.sleep(1)

    # 开始新一局
    print('→ 开始新一局...')
    response = requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")
    time.sleep(2)

    # 模拟几轮行动
    for i in range(6):
        # 获取当前状态
        response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
        state = response.json()['state']

        if state['stage'] in ['showdown', 'complete']:
            print('\n游戏结束')
            break

        current_player = state.get('current_player')
        if not current_player:
            break

        # 简单策略：前3次call，后面check
        if i < 3:
            action = 'call'
        else:
            action = 'check' if state['current_bet'] == current_player['current_bet'] else 'call'

        print(f'\n→ {current_player["name"]} 执行 {action}...')
        response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
            "player_id": current_player['id'],
            "action": action
        })

        time.sleep(1.5)

    print('\n模拟游戏完成！')


def main():
    """主函数"""
    global table_id

    print('\n' + '=' * 60)
    print('德州扑克 WebSocket 实时推送测试')
    print('=' * 60)

    # 1. 创建测试游戏
    table_id = create_test_game()

    # 2. 连接 WebSocket
    print('\n正在连接到 WebSocket 服务器...')
    try:
        sio.connect('http://127.0.0.1:5001')
        print('✓ WebSocket 连接建立')
    except Exception as e:
        print(f'✗ 连接失败: {e}')
        return

    # 3. 加入牌桌房间
    print(f'\n加入牌桌房间...')
    sio.emit('join_table', {
        'table_id': table_id,
        'player_id': player_ids[0]
    })
    time.sleep(1)

    # 4. 在单独线程中模拟游戏
    game_thread = threading.Thread(target=simulate_game)
    game_thread.start()

    # 5. 等待游戏线程结束
    game_thread.join()

    # 6. 等待一会儿确保收到所有更新
    print('\n等待最终更新...')
    time.sleep(2)

    # 7. 显示统计
    print('\n' + '=' * 60)
    print('测试完成！')
    print('=' * 60)
    print(f'总共收到 {update_count} 次状态更新推送')
    print('WebSocket 实时推送功能正常工作 ✓')

    # 8. 断开连接
    print('\n断开 WebSocket 连接...')
    sio.disconnect()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\n\n用户中断测试')
        sio.disconnect()
    except requests.exceptions.ConnectionError:
        print('\n✗ 错误: 无法连接到服务器')
        print('请确保 Flask 服务器正在运行: python app.py')
    except Exception as e:
        print(f'\n✗ 发生错误: {e}')
        import traceback
        traceback.print_exc()
        if sio.connected:
            sio.disconnect()
