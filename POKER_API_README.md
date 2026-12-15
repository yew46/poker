# 德州扑克 API 使用文档

## 项目结构

```
poker/
├── app.py                  # Flask 主应用
├── poker_api.py           # 德州扑克 API 路由
├── poker/                 # 德州扑克核心模块
│   ├── __init__.py       # 包初始化
│   ├── deck.py           # 牌堆和扑克牌类
│   ├── player.py         # 玩家类
│   └── table.py          # 牌桌类
└── POKER_API_README.md   # 本文档
```

## 快速开始

### 1. 启动服务器

```bash
python app.py
```

服务器将在 `http://127.0.0.1:5001` 启动

### 2. 完整游戏流程示例

```bash
# 1. 创建牌桌
curl -X POST http://127.0.0.1:5001/api/tables \
  -H "Content-Type: application/json" \
  -d '{"max_players": 6, "small_blind": 5, "big_blind": 10}'

# 返回：{"success": true, "table_id": "xxx-xxx-xxx", ...}

# 2. 玩家加入牌桌
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/join \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "chips": 1000}'

# 返回：{"success": true, "player_id": "yyy-yyy-yyy", ...}

# 3. 更多玩家加入
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/join \
  -H "Content-Type: application/json" \
  -d '{"name": "Bob", "chips": 1000}'

# 4. 开始新一局
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/start-hand

# 5. 玩家行动
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/action \
  -H "Content-Type: application/json" \
  -d '{"player_id": "PLAYER_ID", "action": "call"}'

# 6. 查看牌桌状态
curl http://127.0.0.1:5001/api/tables/TABLE_ID/state?player_id=PLAYER_ID
```

---

## API 端点详解

### 1. 创建牌桌

**端点**: `POST /api/tables`

**请求体**:
```json
{
  "max_players": 9,      // 可选，默认 9，范围 2-10
  "small_blind": 10,     // 可选，默认 10
  "big_blind": 20        // 可选，默认 20
}
```

**响应示例**:
```json
{
  "success": true,
  "table_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "table": {
    "table_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
    "player_count": 0,
    "max_players": 9,
    "small_blind": 10,
    "big_blind": 20,
    "stage": "waiting",
    "hand_number": 0
  },
  "message": "牌桌创建成功"
}
```

---

### 2. 加入牌桌

**端点**: `POST /api/tables/<table_id>/join`

**请求体**:
```json
{
  "name": "玩家名字",
  "chips": 1000          // 可选，默认 1000
}
```

**响应示例**:
```json
{
  "success": true,
  "player_id": "player-uuid-here",
  "player": {
    "id": "player-uuid-here",
    "name": "Alice",
    "chips": 1000,
    "current_bet": 0,
    "total_bet": 0,
    "folded": false,
    "all_in": false,
    "can_act": true,
    "hand": []
  },
  "message": "Alice 加入牌桌成功"
}
```

**注意**: 保存返回的 `player_id`，后续所有操作都需要它！

---

### 3. 开始新一局

**端点**: `POST /api/tables/<table_id>/start-hand`

**请求体**: 无

**响应示例**:
```json
{
  "success": true,
  "hand_number": 1,
  "message": "第 1 局开始",
  "state": {
    "table_id": "...",
    "hand_number": 1,
    "stage": "preflop",
    "pot": 30,                    // 底池（小盲+大盲）
    "current_bet": 20,            // 当前最高下注（大盲）
    "min_raise": 20,              // 最小加注额
    "small_blind": 10,
    "big_blind": 20,
    "community_cards": [],        // 公共牌（preflop 时为空）
    "players": [
      {
        "id": "player1-id",
        "name": "Alice",
        "chips": 980,             // 已扣除大盲 20
        "current_bet": 20,
        "total_bet": 20,
        "folded": false,
        "all_in": false,
        "can_act": true,
        "hand_count": 2,          // 其他玩家只能看到手牌数量
        "position": 0,
        "is_dealer": false,
        "is_current": false
      },
      {
        "id": "player2-id",
        "name": "Bob",
        "chips": 990,             // 已扣除小盲 10
        "current_bet": 10,
        "total_bet": 10,
        "folded": false,
        "all_in": false,
        "can_act": true,
        "hand_count": 2,
        "position": 1,
        "is_dealer": true,
        "is_current": true        // 当前轮到 Bob 行动
      }
    ],
    "current_player": {
      "id": "player2-id",
      "name": "Bob",
      ...
    },
    "dealer_position": 1,
    "max_players": 9,
    "can_start": true
  }
}
```

**游戏阶段说明**:
- `waiting`: 等待玩家
- `preflop`: 翻牌前（每人有 2 张底牌，无公共牌）
- `flop`: 翻牌（3 张公共牌）
- `turn`: 转牌（4 张公共牌）
- `river`: 河牌（5 张公共牌）
- `showdown`: 摊牌
- `complete`: 本局结束

---

### 4. 玩家行动

**端点**: `POST /api/tables/<table_id>/action`

**请求体**:
```json
{
  "player_id": "your-player-id",
  "action": "fold|check|call|raise|all_in",
  "amount": 100              // 仅对 raise 有效，表示加注到的总金额
}
```

**行动类型说明**:

| 行动 | 说明 | 何时可用 |
|------|------|----------|
| `fold` | 弃牌 | 任何时候 |
| `check` | 过牌（不下注） | 当前下注为 0 或已跟注 |
| `call` | 跟注到当前最高下注 | 有人下注时 |
| `raise` | 加注 | 任何时候（需指定 amount） |
| `all_in` | 全下（押上所有筹码） | 任何时候 |

**响应示例 - 跟注**:
```json
{
  "success": true,
  "action": "call",
  "player": "Bob",
  "amount": 10,              // 实际下注金额
  "state": {
    // 更新后的牌桌状态
    ...
  }
}
```

**响应示例 - 加注**:
```json
{
  "success": true,
  "action": "raise",
  "player": "Alice",
  "amount": 40,
  "new_bet": 60,             // 新的最高下注
  "state": {
    ...
  }
}
```

**错误响应示例**:
```json
{
  "success": false,
  "error": "不是该玩家的回合"
}
```

---

### 5. 获取牌桌状态

**端点**: `GET /api/tables/<table_id>/state`

**查询参数**:
- `player_id` (可选): 玩家 ID，用于查看自己的手牌

**示例**:
```bash
# 不带 player_id - 看不到任何人的手牌
curl http://127.0.0.1:5001/api/tables/TABLE_ID/state

# 带 player_id - 可以看到自己的手牌
curl http://127.0.0.1:5001/api/tables/TABLE_ID/state?player_id=YOUR_PLAYER_ID
```

**响应示例**:
```json
{
  "success": true,
  "state": {
    "table_id": "...",
    "hand_number": 1,
    "stage": "flop",
    "pot": 100,
    "current_bet": 50,
    "min_raise": 20,
    "small_blind": 10,
    "big_blind": 20,
    "community_cards": [
      {
        "suit": "♠",
        "suit_en": "spades",
        "rank": "A",
        "value": 14,
        "display": "♠A"
      },
      {
        "suit": "♥",
        "suit_en": "hearts",
        "rank": "K",
        "value": 13,
        "display": "♥K"
      },
      {
        "suit": "♦",
        "suit_en": "diamonds",
        "rank": "Q",
        "value": 12,
        "display": "♦Q"
      }
    ],
    "players": [
      {
        "id": "player1-id",
        "name": "Alice",
        "chips": 950,
        "current_bet": 50,
        "total_bet": 50,
        "folded": false,
        "all_in": false,
        "can_act": true,
        "hand": [              // 如果是自己，能看到手牌
          {
            "suit": "♣",
            "suit_en": "clubs",
            "rank": "10",
            "value": 10,
            "display": "♣10"
          },
          {
            "suit": "♠",
            "suit_en": "spades",
            "rank": "J",
            "value": 11,
            "display": "♠J"
          }
        ],
        "position": 0,
        "is_dealer": false,
        "is_current": true
      },
      {
        "id": "player2-id",
        "name": "Bob",
        "chips": 950,
        "current_bet": 50,
        "total_bet": 50,
        "folded": false,
        "all_in": false,
        "can_act": true,
        "hand_count": 2,       // 其他玩家只能看到手牌数量
        "position": 1,
        "is_dealer": true,
        "is_current": false
      }
    ],
    "current_player": {
      "id": "player1-id",
      "name": "Alice",
      ...
    },
    "dealer_position": 1,
    "max_players": 9,
    "can_start": true
  }
}
```

---

### 6. 列出所有牌桌

**端点**: `GET /api/tables`

**响应示例**:
```json
{
  "success": true,
  "count": 2,
  "tables": [
    {
      "table_id": "table-1-id",
      "player_count": 4,
      "max_players": 9,
      "small_blind": 10,
      "big_blind": 20,
      "stage": "flop",
      "hand_number": 3
    },
    {
      "table_id": "table-2-id",
      "player_count": 2,
      "max_players": 6,
      "small_blind": 5,
      "big_blind": 10,
      "stage": "waiting",
      "hand_number": 0
    }
  ]
}
```

---

### 7. 删除牌桌（测试用）

**端点**: `DELETE /api/tables/<table_id>`

**响应示例**:
```json
{
  "success": true,
  "message": "牌桌已删除"
}
```

---

## 完整游戏流程示例（Python）

```python
import requests
import json

BASE_URL = "http://127.0.0.1:5001/api"

# 1. 创建牌桌
response = requests.post(f"{BASE_URL}/tables", json={
    "max_players": 6,
    "small_blind": 5,
    "big_blind": 10
})
table_id = response.json()['table_id']
print(f"牌桌创建成功: {table_id}")

# 2. 添加玩家
players = []
for name in ["Alice", "Bob", "Charlie"]:
    response = requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
        "name": name,
        "chips": 1000
    })
    player_id = response.json()['player_id']
    players.append({"name": name, "id": player_id})
    print(f"{name} 加入牌桌，ID: {player_id}")

# 3. 开始游戏
response = requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")
print(f"游戏开始，第 {response.json()['hand_number']} 局")

# 4. 查看状态
response = requests.get(f"{BASE_URL}/tables/{table_id}/state",
                       params={"player_id": players[0]['id']})
state = response.json()['state']
print(f"当前阶段: {state['stage']}")
print(f"底池: {state['pot']}")
print(f"轮到: {state['current_player']['name']}")

# 5. 玩家行动
current_player_id = state['current_player']['id']
response = requests.post(f"{BASE_URL}/tables/{table_id}/action", json={
    "player_id": current_player_id,
    "action": "call"
})
print(f"{response.json()['player']} 进行了 {response.json()['action']} 操作")
```

---

## 游戏规则说明

### 盲注
- 每局开始时，庄家后第一个玩家付小盲，第二个玩家付大盲
- 第一轮下注从大盲后第一个玩家开始

### 下注轮次
1. **Preflop（翻牌前）**: 每人 2 张底牌，无公共牌
2. **Flop（翻牌）**: 发 3 张公共牌
3. **Turn（转牌）**: 再发 1 张公共牌（共 4 张）
4. **River（河牌）**: 再发 1 张公共牌（共 5 张）
5. **Showdown（摊牌）**: 比较牌型，决定胜负

### 当前版本限制
- ⚠️ **暂不支持自动判定胜负**：需要玩家自行比较牌型
- ⚠️ **暂不支持边池（side pot）**：全下玩家的处理需要优化
- ⚠️ **暂不支持多桌同时进行**：但可以创建多个牌桌

### 未来扩展方向
1. 实现牌型判定算法（同花顺、四条、葫芦等）
2. 自动结算和分配底池
3. 支持边池（side pot）处理
4. 添加数据库持久化
5. 添加 WebSocket 支持实时通知
6. 添加游戏历史记录
7. 添加玩家统计数据

---

## 错误处理

所有错误响应都遵循统一格式：

```json
{
  "success": false,
  "error": "错误描述"
}
```

常见错误：
- `400 Bad Request`: 参数错误或请求无效
- `404 Not Found`: 牌桌或资源不存在
- `500 Internal Server Error`: 服务器内部错误

---

## 开发提示

### 内存存储
当前使用内存字典存储所有牌桌：
```python
# poker_api.py
tables = {}  # 全局变量
```

**优点**:
- 简单快速
- 无需配置数据库

**缺点**:
- 服务器重启数据丢失
- 不支持多进程部署

### 迁移到数据库
未来可以轻松替换为数据库存储：

```python
# 替换
tables[table_id] = table

# 为
db.session.add(table)
db.session.commit()
```

建议使用 SQLAlchemy ORM，只需修改 `poker_api.py`，核心类（`Player`, `Table`, `Deck`）无需改动。

---

## 测试建议

推荐使用 Postman 或 curl 测试 API：

1. **Postman Collection**: 可以保存所有请求，方便重复测试
2. **环境变量**: 设置 `table_id` 和 `player_id` 为环境变量
3. **自动化测试**: 可以编写 Python 脚本批量测试

---

## WebSocket 实时推送

### 概述

从现在开始，德州扑克后端支持 **WebSocket 实时推送**功能。当牌桌状态发生变化时（如玩家加入、行动、阶段变化等），服务器会自动向所有连接到该牌桌的客户端广播最新状态，无需轮询。

### 技术栈

- **Flask-SocketIO**: WebSocket 实现
- **Socket.IO 协议**: 兼容多种传输方式（WebSocket、长轮询等）
- **房间机制**: 每个牌桌对应一个独立的房间

### 连接方式

**服务器地址**: `ws://127.0.0.1:5001` 或 `http://127.0.0.1:5001` (Socket.IO 会自动协商)

### WebSocket 事件

#### 1. 客户端事件（发送到服务器）

##### `join_table` - 加入牌桌房间

```javascript
socket.emit('join_table', {
  table_id: 'your-table-id',
  player_id: 'your-player-id'  // 可选
});
```

**响应**:
```javascript
socket.on('joined_table', (data) => {
  console.log('成功加入牌桌:', data.table_id);
});
```

##### `leave_table` - 离开牌桌房间

```javascript
socket.emit('leave_table', {
  table_id: 'your-table-id'
});
```

**响应**:
```javascript
socket.on('left_table', (data) => {
  console.log('已离开牌桌:', data.table_id);
});
```

#### 2. 服务器事件（服务器推送）

##### `connected` - 连接成功

```javascript
socket.on('connected', (data) => {
  console.log('连接成功:', data.message);
});
```

##### `table_state_updated` - 牌桌状态更新（核心事件）

每当牌桌状态变化时触发，包括：
- 玩家加入
- 开始新一局
- 玩家行动（fold / check / call / raise / all_in）
- 阶段变化（preflop → flop → turn → river → showdown）

```javascript
socket.on('table_state_updated', (data) => {
  console.log('事件类型:', data.event_type);
  console.log('牌桌ID:', data.table_id);
  console.log('最新状态:', data.state);

  // 更新 UI
  updateGameUI(data.state);
});
```

**data 结构**:
```json
{
  "event_type": "player_action_call",  // 事件类型
  "table_id": "table-uuid",
  "state": {
    // 完整的牌桌状态（同 GET /api/tables/<id>/state 的返回）
    "stage": "flop",
    "pot": 150,
    "current_bet": 50,
    "community_cards": [...],
    "players": [...],
    "current_player": {...},
    ...
  }
}
```

**事件类型列表**:
- `player_joined`: 玩家加入牌桌
- `hand_started`: 开始新一局
- `player_action_fold`: 玩家弃牌
- `player_action_check`: 玩家过牌
- `player_action_call`: 玩家跟注
- `player_action_raise`: 玩家加注
- `player_action_all_in`: 玩家全下

---

### 前端示例（原生 JavaScript）

```html
<!DOCTYPE html>
<html>
<head>
  <title>德州扑克 WebSocket 测试</title>
  <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
</head>
<body>
  <h1>德州扑克实时状态</h1>
  <div id="status">未连接</div>
  <div id="game-state"></div>

  <script>
    // 连接到 WebSocket 服务器
    const socket = io('http://127.0.0.1:5001');

    // 监听连接成功
    socket.on('connected', (data) => {
      document.getElementById('status').innerText = '已连接';
      console.log('连接成功:', data.message);

      // 加入牌桌房间
      socket.emit('join_table', {
        table_id: 'YOUR_TABLE_ID',
        player_id: 'YOUR_PLAYER_ID'
      });
    });

    // 监听加入房间成功
    socket.on('joined_table', (data) => {
      console.log('成功加入牌桌:', data.table_id);
    });

    // 监听牌桌状态更新（核心）
    socket.on('table_state_updated', (data) => {
      console.log('📢 状态更新:', data.event_type);
      console.log('最新状态:', data.state);

      // 更新 UI
      const stateDiv = document.getElementById('game-state');
      stateDiv.innerHTML = `
        <h2>牌桌状态</h2>
        <p><strong>阶段:</strong> ${data.state.stage}</p>
        <p><strong>底池:</strong> ${data.state.total_pot}</p>
        <p><strong>当前下注:</strong> ${data.state.current_bet}</p>
        <p><strong>公共牌:</strong> ${
          data.state.community_cards.map(c => c.display).join(', ') || '无'
        }</p>
        <p><strong>当前玩家:</strong> ${
          data.state.current_player ? data.state.current_player.name : '无'
        }</p>
      `;
    });

    // 监听连接断开
    socket.on('disconnect', () => {
      document.getElementById('status').innerText = '已断开';
      console.log('连接已断开');
    });
  </script>
</body>
</html>
```

---

### 前端示例（React + socket.io-client）

```bash
npm install socket.io-client
```

```javascript
import { useEffect, useState } from 'react';
import io from 'socket.io-client';

function PokerGame({ tableId, playerId }) {
  const [gameState, setGameState] = useState(null);
  const [socket, setSocket] = useState(null);

  useEffect(() => {
    // 连接到服务器
    const newSocket = io('http://127.0.0.1:5001');
    setSocket(newSocket);

    // 监听连接成功
    newSocket.on('connected', (data) => {
      console.log('连接成功:', data.message);

      // 加入牌桌房间
      newSocket.emit('join_table', {
        table_id: tableId,
        player_id: playerId
      });
    });

    // 监听牌桌状态更新
    newSocket.on('table_state_updated', (data) => {
      console.log('📢 状态更新:', data.event_type);
      setGameState(data.state);
    });

    // 清理函数
    return () => {
      newSocket.emit('leave_table', { table_id: tableId });
      newSocket.close();
    };
  }, [tableId, playerId]);

  if (!gameState) {
    return <div>等待游戏状态...</div>;
  }

  return (
    <div>
      <h2>德州扑克</h2>
      <p>阶段: {gameState.stage}</p>
      <p>底池: {gameState.total_pot}</p>
      <p>当前下注: {gameState.current_bet}</p>
      <div>
        <h3>公共牌</h3>
        {gameState.community_cards.map((card, i) => (
          <span key={i}>{card.display} </span>
        ))}
      </div>
      <div>
        <h3>玩家</h3>
        {gameState.players.map((player) => (
          <div key={player.id}>
            {player.name}: {player.chips} 筹码
            {player.is_current && ' ⭐ (当前玩家)'}
          </div>
        ))}
      </div>
    </div>
  );
}

export default PokerGame;
```

---

### 兼容性说明

#### REST API 仍然可用
WebSocket 是**增强功能**，不影响现有 REST API：
- 如果不使用 WebSocket，仍然可以通过轮询 `GET /api/tables/<id>/state` 获取状态
- 所有 API 端点保持不变

#### 生产环境建议
- 使用 `nginx` 或其他反向代理支持 WebSocket
- 配置 CORS：当前为 `cors_allowed_origins="*"`，生产环境应限制具体域名
- 使用 `gunicorn` + `eventlet` 或 `gevent` 部署

---

### Python 客户端测试示例

```python
import socketio
import time

# 创建 Socket.IO 客户端
sio = socketio.Client()

@sio.on('connected')
def on_connected(data):
    print('✓ 连接成功:', data['message'])

    # 加入牌桌房间
    sio.emit('join_table', {
        'table_id': 'YOUR_TABLE_ID',
        'player_id': 'YOUR_PLAYER_ID'
    })

@sio.on('joined_table')
def on_joined(data):
    print(f'✓ 成功加入牌桌: {data["table_id"]}')

@sio.on('table_state_updated')
def on_state_update(data):
    print(f'\n📢 状态更新: {data["event_type"]}')
    print(f'   阶段: {data["state"]["stage"]}')
    print(f'   底池: {data["state"]["total_pot"]}')
    print(f'   当前玩家: {data["state"].get("current_player", {}).get("name", "无")}')

@sio.on('disconnect')
def on_disconnect():
    print('✗ 连接已断开')

# 连接到服务器
print('正在连接到服务器...')
sio.connect('http://127.0.0.1:5001')

# 保持连接
try:
    sio.wait()
except KeyboardInterrupt:
    print('\n正在断开连接...')
    sio.disconnect()
```

---

## 联系与反馈

如有问题或建议，欢迎反馈！

Happy Coding! 🎲♠️♥️♦️♣️
