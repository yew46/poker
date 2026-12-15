import eventlet
eventlet.monkey_patch()

from flask import Flask, jsonify, request
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
from datetime import datetime
from poker_api import poker_bp
import os

app = Flask(__name__)

# 配置 CORS
# 开发环境：允许所有来源
# 生产环境：只允许你的域名
if os.environ.get('FLASK_ENV') == 'production':
    CORS(app, origins=['https://paulpokeroom.com', 'https://www.paulpokeroom.com'])
else:
    CORS(app, origins="*")

# 初始化 SocketIO
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

# 注册德州扑克 API 蓝图
app.register_blueprint(poker_bp)

# 将 socketio 实例注入到 poker_api 中，用于推送状态
from poker_api import set_socketio
set_socketio(socketio)

# 示例数据存储
tasks = [
    {"id": 1, "title": "学习Flask", "completed": False},
    {"id": 2, "title": "创建API", "completed": True}
]


@app.route('/')
def home():
    """主页路由"""
    return jsonify({
        "message": "欢迎使用 Flask 后端API！",
        "timestamp": datetime.now().isoformat(),
        "endpoints": {
            "/": "主页信息",
            "/api/hello/<name>": "个性化问候",
            "/api/tasks": "任务管理 - 获取所有任务（GET）或创建新任务（POST）",
            "/api/tasks/<id>": "任务管理 - 获取、更新或删除特定任务",
            "--- 德州扑克 API ---": "---",
            "/api/tables [POST]": "创建新牌桌",
            "/api/tables [GET]": "列出所有牌桌",
            "/api/tables/<table_id>/join [POST]": "加入牌桌",
            "/api/tables/<table_id>/start-hand [POST]": "开始新一局",
            "/api/tables/<table_id>/action [POST]": "玩家行动",
            "/api/tables/<table_id>/state [GET]": "获取牌桌状态"
        }
    })


@app.route('/api/hello/<name>')
def hello(name):
    """个性化问候"""
    return jsonify({
        "message": f"你好, {name}！",
        "timestamp": datetime.now().isoformat()
    })


@app.route('/api/tasks', methods=['GET', 'POST'])
def handle_tasks():
    """获取所有任务或创建新任务"""
    if request.method == 'GET':
        return jsonify({
            "success": True,
            "data": tasks,
            "count": len(tasks)
        })

    elif request.method == 'POST':
        data = request.get_json()
        if not data or 'title' not in data:
            return jsonify({
                "success": False,
                "error": "请提供任务标题"
            }), 400

        new_task = {
            "id": len(tasks) + 1,
            "title": data['title'],
            "completed": data.get('completed', False)
        }
        tasks.append(new_task)

        return jsonify({
            "success": True,
            "data": new_task,
            "message": "任务创建成功"
        }), 201


@app.route('/api/tasks/<int:task_id>', methods=['GET', 'PUT', 'DELETE'])
def handle_task(task_id):
    """获取、更新或删除特定任务"""
    task = next((t for t in tasks if t['id'] == task_id), None)

    if not task:
        return jsonify({
            "success": False,
            "error": "任务不存在"
        }), 404

    if request.method == 'GET':
        return jsonify({
            "success": True,
            "data": task
        })

    elif request.method == 'PUT':
        data = request.get_json()
        if 'title' in data:
            task['title'] = data['title']
        if 'completed' in data:
            task['completed'] = data['completed']

        return jsonify({
            "success": True,
            "data": task,
            "message": "任务更新成功"
        })

    elif request.method == 'DELETE':
        tasks.remove(task)
        return jsonify({
            "success": True,
            "message": "任务删除成功"
        })


@app.errorhandler(404)
def not_found(error):
    """404错误处理"""
    return jsonify({
        "success": False,
        "error": "未找到请求的资源"
    }), 404


@app.errorhandler(500)
def internal_error(error):
    """500错误处理"""
    return jsonify({
        "success": False,
        "error": "服务器内部错误"
    }), 500


# ==================== WebSocket 事件处理 ====================

@socketio.on('connect')
def handle_connect():
    """客户端连接时触发"""
    print(f"[WebSocket] 客户端已连接: {request.sid}")
    emit('connected', {'message': '成功连接到德州扑克服务器'})


@socketio.on('disconnect')
def handle_disconnect():
    """客户端断开连接时触发"""
    from poker_api import unregister_player_session, cleanup_player_on_disconnect

    # 注销玩家会话
    session = unregister_player_session(request.sid)
    if session:
        cleanup_player_on_disconnect(session['player_id'], session['table_id'])
    print(f"[WebSocket] 客户端已断开: {request.sid}")


@socketio.on('join_table')
def handle_join_table(data):
    """
    客户端加入牌桌房间

    data = {
        "table_id": "uuid-string",
        "player_id": "uuid-string"  # 可选
    }
    """
    table_id = data.get('table_id')
    player_id = data.get('player_id')

    if not table_id:
        emit('error', {'message': '缺少 table_id'})
        return

    room = f"table_{table_id}"
    join_room(room)

    # 注册玩家会话（如果提供了 player_id）
    if player_id:
        from poker_api import register_player_session
        register_player_session(request.sid, table_id, player_id)

    print(f"[WebSocket] 客户端 {request.sid} (玩家 {player_id}) 加入房间: {room}")
    emit('joined_table', {
        'message': f'成功加入牌桌 {table_id}',
        'table_id': table_id,
        'player_id': player_id
    })
    from poker_api import broadcast_table_state
    broadcast_table_state(table_id, event_type='player_connected')


@socketio.on('leave_table')
def handle_leave_table(data):
    """
    客户端离开牌桌房间

    data = {
        "table_id": "uuid-string"
    }
    """
    table_id = data.get('table_id')

    if not table_id:
        emit('error', {'message': '缺少 table_id'})
        return

    room = f"table_{table_id}"
    leave_room(room)

    # 注销玩家会话
    from poker_api import unregister_player_session
    unregister_player_session(request.sid)

    print(f"[WebSocket] 客户端 {request.sid} 离开房间: {room}")
    emit('left_table', {
        'message': f'已离开牌桌 {table_id}',
        'table_id': table_id
    })


@socketio.on('send_chat_message')
def handle_chat_message(data):
    """Accept table chat only from the player bound to this socket."""
    from poker_api import session_to_player, tables, persist_table

    session = session_to_player.get(request.sid)
    if not session:
        emit('chat_error', {'message': '请先加入牌桌'})
        return

    table_id = session['table_id']
    player_id = session['player_id']
    if data.get('table_id') != table_id or data.get('player_id') != player_id:
        emit('chat_error', {'message': '聊天身份验证失败'})
        return

    table = tables.get(table_id)
    if not table:
        emit('chat_error', {'message': '牌桌不存在'})
        return

    try:
        message = table.add_chat_message(player_id, data.get('text', ''))
    except ValueError as exc:
        emit('chat_error', {'message': str(exc)})
        return
    persist_table(table_id)

    socketio.emit(
        'chat_message',
        {'table_id': table_id, 'message': message},
        room=f'table_{table_id}'
    )


if __name__ == '__main__':
    print("=" * 50)
    print("Flask + WebSocket 服务器启动中...")
    print("访问 http://127.0.0.1:5001 查看API")
    print("WebSocket: ws://127.0.0.1:5001")
    print("按 Ctrl+C 停止服务器")
    print("=" * 50)
    def maintenance_loop():
        from poker_api import run_table_maintenance
        while True:
            run_table_maintenance()
            socketio.sleep(0.5)

    socketio.start_background_task(maintenance_loop)
    socketio.run(app, host='0.0.0.0', port=5001, debug=False)
