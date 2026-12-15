# 德州扑克边池（Side Pot）功能文档

## 功能概述

本次更新为德州扑克后端实现了完整的**边池（Side Pot）系统**，支持多玩家不同筹码all-in的复杂场景。

## 新增功能

✅ **完整的边池管理系统**
✅ **多玩家all-in支持**
✅ **一人all-in后其他人继续下注**
✅ **正确的筹码分配到各个池**
✅ **每个池独立结算**
✅ **支持复杂多边池场景**

---

## 核心概念

### 什么是边池？

在德州扑克中，当玩家筹码不足无法跟注时会all-in（全下）。此时会产生边池：

**场景示例**：
- Alice：100筹码 all-in
- Bob：200筹码 all-in
- Charlie：400筹码 all-in

**底池分配**：
1. **主池（Main Pot）**：300筹码（每人100）
   - 有资格竞争：Alice、Bob、Charlie（3人）

2. **边池1（Side Pot 1）**：200筹码（每人100）
   - 有资格竞争：Bob、Charlie（2人）
   - Alice因为只下注了100，无法竞争这个池

3. **边池2（Side Pot 2）**：200筹码
   - 有资格竞争：Charlie（1人）
   - Charlie独赢这个池

---

## 技术实现

### 1. Pot 和 PotManager 类

#### poker/pot.py

```python
class Pot:
    """表示一个底池"""
    def __init__(self, pot_type='main'):
        self.type = pot_type  # 'main' 或 'side'
        self.amount = 0  # 池中筹码
        self.eligible_player_ids = set()  # 有资格竞争此池的玩家ID

class PotManager:
    """底池管理器"""
    def __init__(self):
        self.pots = []  # 所有底池列表

    def distribute_bets(self, player_bets):
        """将玩家下注分配到各个底池"""
        # 按下注金额排序
        # 创建主池和边池
        # 分配筹码到各个池
```

### 2. Table 类更新

#### 主要变化

```python
class Table:
    def __init__(self, ...):
        # 使用底池管理器替代单一pot变量
        self.pot_manager = PotManager()

        # 新增下注轮次跟踪
        self.players_acted_this_round = set()
        self.last_aggressor_index = -1
```

#### 下注流程改进

```python
def _is_betting_round_complete(self):
    """判断本轮下注是否完成"""
    # 检查所有能行动的玩家是否都已行动
    # 检查下注金额是否一致

def _complete_betting_round(self):
    """完成当前下注轮，收集筹码到底池"""
    # 收集所有玩家的total_bet
    # 调用pot_manager.distribute_bets()
    # 重置玩家本轮下注
    # 进入下一阶段
```

#### 摊牌结算

```python
def _perform_showdown(self):
    """执行摊牌结算（支持边池）"""
    # 对每个池：
    #   1. 找出eligible且未弃牌的玩家
    #   2. 评估手牌
    #   3. 找出赢家
    #   4. 分配筹码
    #   5. 记录结算结果
```

---

## API 变化

### 获取牌桌状态

**端点**：`GET /api/tables/<table_id>/state`

**响应变化**：

```json
{
  "success": true,
  "state": {
    "pots": [
      {
        "type": "main",
        "amount": 300,
        "eligible_count": 3,
        "eligible_player_ids": ["id1", "id2", "id3"]
      },
      {
        "type": "side",
        "amount": 200,
        "eligible_count": 2,
        "eligible_player_ids": ["id2", "id3"]
      }
    ],
    "total_pot": 500,  // 所有池的总和
    // ... 其他字段
  }
}
```

### 摊牌结果

```json
{
  "showdown_result": {
    "pots": [
      {
        "type": "main",
        "amount": 300,
        "eligible_count": 3,
        "winners": [
          {
            "player_name": "Alice",
            "winnings": 300,
            "hand": {
              "rank": "Full House",
              "description": "Aces full of Kings",
              "best_five": [...]
            }
          }
        ]
      },
      {
        "type": "side",
        "amount": 200,
        "eligible_count": 2,
        "winners": [
          {
            "player_name": "Bob",
            "winnings": 200,
            "hand": {...}
          }
        ]
      }
    ]
  }
}
```

---

## 测试场景

### 场景1：三个玩家不同筹码all-in

```python
# Alice: 100, Bob: 200, Charlie: 400
# 所有人preflop all-in

# 预期底池：
# - 主池: 300 (3人)
# - 边池1: 200 (Bob, Charlie)
# - 边池2: 200 (Charlie独赢)
```

**测试结果**：
```
底池信息：
  1. MAIN POT: 300 筹码 (eligible: 3 玩家)
  2. SIDE POT: 200 筹码 (eligible: 2 玩家)
  3. SIDE POT: 200 筹码 (eligible: 1 玩家)
```

✅ **通过** - 底池分配正确

### 场景2：一人all-in，其他人继续下注

```python
# Alice: 50 (all-in)
# Bob: 500 (raise到100)
# Charlie: 500 (call 100)

# 预期底池：
# - 主池: 150 (Alice能赢的部分)
# - 边池: 100 (Bob和Charlie之间)
```

**测试结果**：
```
底池信息：
  1. MAIN POT: 150 筹码 (eligible: 3 玩家)
  2. SIDE POT: 100 筹码 (eligible: 2 玩家)

摊牌结果：
  MAIN POT (150 筹码):
    🏆 Alice 赢得 150 筹码
       牌型: Straight - Eight-high Straight

  SIDE POT (100 筹码):
    🏆 Bob 赢得 100 筹码
       牌型: One Pair - Pair of Sixes
```

✅ **通过** - Alice赢主池，Bob赢边池

### 场景3：复杂多边池

```python
# 4个玩家：50, 150, 300, 600
# 所有人all-in

# 预期底池：
# - 主池: 200 (4人)
# - 边池1: 300 (后3人)
# - 边池2: 300 (后2人)
# - 边池3: 300 (最后1人)
```

**测试结果**：
```
底池信息：
  1. MAIN POT: 200 筹码 (eligible: 4 玩家)
  2. SIDE POT: 300 筹码 (eligible: 3 玩家)
  3. SIDE POT: 300 筹码 (eligible: 2 玩家)
  4. SIDE POT: 300 筹码 (eligible: 1 玩家)
```

✅ **通过** - 所有边池正确创建

---

## 关键改进

### 1. 下注流程完善

**之前的问题**：
- all-in后无法正确处理其他玩家继续下注
- 下注轮次判断不准确

**现在的解决方案**：
- 使用`players_acted_this_round`跟踪已行动玩家
- 严格检查所有玩家是否已行动且下注一致
- 加注后重置行动记录，确保其他玩家重新行动

### 2. 筹码分配算法

**核心逻辑**（`PotManager.distribute_bets`）：

1. 按玩家下注金额从小到大排序
2. 对每个下注级别：
   - 计算该级别的增量
   - 计算参与该级别的玩家数
   - 创建对应的池并分配筹码
   - 记录有资格竞争该池的玩家
3. 当下注金额有差距时自动创建新的边池

### 3. 摊牌结算优化

**对每个池独立结算**：
1. 找出该池的eligible玩家
2. 评估这些玩家的手牌
3. 找出赢家（可能多人平分）
4. 分配筹码并记录结果

---

## 使用示例

### Python代码示例

```python
import requests

BASE_URL = "http://127.0.0.1:5001/api"

# 创建牌桌
response = requests.post(f"{BASE_URL}/tables", json={
    "max_players": 6,
    "small_blind": 5,
    "big_blind": 10
})
table_id = response.json()['table_id']

# 添加玩家（不同筹码）
for name, chips in [("Alice", 100), ("Bob", 200), ("Charlie", 400)]:
    requests.post(f"{BASE_URL}/tables/{table_id}/join", json={
        "name": name,
        "chips": chips
    })

# 开始游戏
requests.post(f"{BASE_URL}/tables/{table_id}/start-hand")

# 玩家all-in
# ... (玩家行动逻辑)

# 查看底池状态
response = requests.get(f"{BASE_URL}/tables/{table_id}/state")
pots = response.json()['state']['pots']
for pot in pots:
    print(f"{pot['type']}: {pot['amount']} chips, {pot['eligible_count']} eligible")
```

### curl示例

```bash
# 查看牌桌状态
curl http://127.0.0.1:5001/api/tables/TABLE_ID/state

# 玩家all-in
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/action \
  -H "Content-Type: application/json" \
  -d '{"player_id": "PLAYER_ID", "action": "all_in"}'
```

---

## 运行测试

```bash
# 确保服务器运行
python app.py

# 在另一个终端运行边池测试
python test_side_pot.py
```

---

## 文件结构

```
poker/
├── __init__.py           # 导出所有模块
├── deck.py              # 扑克牌和牌堆
├── player.py            # 玩家管理
├── hand_evaluator.py    # 牌型判定
├── pot.py               # 底池管理 ⭐新增
└── table.py             # 牌桌逻辑（已重写支持边池）⭐更新

test_side_pot.py         # 边池测试脚本 ⭐新增
```

---

## 已知限制

### 当前版本支持

✅ 多玩家all-in
✅ 一人all-in后其他人继续下注
✅ 复杂多边池场景
✅ 每个池独立结算
✅ 多赢家平分底池

### 未来可优化

🔲 支持玩家中途加入/离开
🔲 处理断线重连
🔲 优化边池显示界面
🔲 添加详细的游戏日志

---

## 技术亮点

1. **清晰的模块分离**：Pot管理独立于Table逻辑
2. **灵活的底池系统**：支持任意数量的边池
3. **正确的筹码流向**：每笔筹码都能追踪
4. **完整的中文注释**：便于理解和维护
5. **全面的测试覆盖**：多种场景验证

---

## 总结

边池系统的实现让德州扑克后端能够处理真实游戏中的复杂场景。现在系统支持：

- ✅ 基础游戏流程
- ✅ 牌型判定和比较
- ✅ 自动摊牌结算
- ✅ **完整的边池系统**（新）
- ✅ **复杂all-in场景**（新）
- ✅ **每个池独立结算**（新）

可以直接用于构建专业级的德州扑克应用！🎲♠️♥️♦️♣️
