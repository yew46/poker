# 座位选择功能实现总结

## ✅ 已完成的修改

### 1. 后端修改 (Python/Flask)

#### Player 类 (`poker/player.py`)
- ✅ 添加 `seat_index` 属性（默认 -1 表示未坐下）
- ✅ 在 `to_dict()` 方法中包含 `seat_index`

#### Table 类 (`poker/table.py`)
- ✅ 修改 `add_player()` 支持 `seat_index` 参数
- ✅ 新增 `sit_player(player_id, seat_index)` - 玩家坐下
- ✅ 新增 `stand_player(player_id)` - 玩家站起
- ✅ 新增 `get_seated_players()` - 获取已坐下的玩家列表
- ✅ 修改 `can_start_hand()` - 只统计已坐下的玩家

#### API 路由 (`poker_api.py`)
- ✅ `POST /api/tables/{id}/sit` - 坐下到指定座位
  ```json
  {
    "player_id": "uuid",
    "seat_index": 0
  }
  ```
- ✅ `POST /api/tables/{id}/stand` - 站起离开座位
  ```json
  {
    "player_id": "uuid"
  }
  ```
- ✅ 两个 API 都会通过 WebSocket 广播状态更新

### 2. 前端修改 (React)

#### Zustand Store (`poker-client/src/store/useGameStore.js`)
- ✅ 添加 `seatIndex` 状态（-1 表示未坐下）
- ✅ 添加 `isSeated` 状态（boolean）
- ✅ 修改 `setGameState()` 自动更新座位状态

#### TablePage 组件 (`poker-client/src/pages/TablePage.jsx`)
完全重构，实现以下功能：

**核心功能：**
- ✅ 观察者模式：用户进入牌桌默认为观察者，不自动坐下
- ✅ 9 座位圆形布局：使用三角函数计算座位位置
- ✅ 座位三种状态：
  1. **空座位** - 显示 "坐下 (Sit Down)" 按钮
  2. **已有人** - 显示玩家昵称、筹码、手牌等
  3. **当前用户** - 高亮显示，包含"站起"按钮

**UI 特性：**
- ✅ 顶部状态栏显示：已坐下/观察中
- ✅ 中心区域：底池金额 + 公共牌
- ✅ 座位卡片：
  - 座位号显示
  - 玩家信息（昵称、筹码）
  - 庄家标记 (D)
  - 手牌显示（仅自己可见）
  - 买入按钮（仅自己的座位）
  - 站起按钮（仅自己的座位）
- ✅ 操作按钮区域：只有已坐下且轮到自己时才显示
- ✅ 自动开始下一局：已坐下的玩家 2 秒后自动开始

**新增函数：**
```javascript
handleSit(seatIdx)    // 坐下到指定座位
handleStand()         // 站起离开座位
```

## 🎮 使用流程

1. **用户进入牌桌** → 观察者模式（状态栏显示"观察中"）
2. **选择空座位** → 点击 "坐下 (Sit Down)" 按钮
3. **成功坐下** → 状态栏显示"已坐下 (座位 X)"
4. **参与游戏** → 可以进行下注、开始新局等操作
5. **离开座位** → 点击 "站起" 按钮返回观察者模式

## 📡 WebSocket 事件

- `player_sat` - 玩家坐下时广播
- `player_stood` - 玩家站起时广播
- `table_state_updated` - 所有客户端实时同步

## 🔧 座位布局算法

使用圆形布局，9 个座位均匀分布：

```javascript
const angle = (index * 40) - 90;  // 每个座位间隔 40 度
const radius = 45;                 // 半径百分比
const x = 50 + radius * Math.cos(angle * Math.PI / 180);
const y = 50 + radius * Math.sin(angle * Math.PI / 180);
```

## ✨ 关键特性

1. **观察者模式** - 进入牌桌不自动加入，可以观看游戏
2. **座位选择** - 9 个座位自由选择
3. **实时同步** - WebSocket 广播所有座位变化
4. **权限控制** - 只有已坐下的玩家才能参与游戏
5. **流畅体验** - 自动开始下一局、买入筹码等功能保留

## 🚀 部署

修改已完成，现在需要：

1. 上传代码到 VPS
2. 重新构建前端：`npm run build`
3. 重启 Flask 服务：`systemctl restart poker`
4. 重启 Nginx：`systemctl restart nginx`

访问 https://paulpokeroom.com 即可体验新的座位选择功能！
