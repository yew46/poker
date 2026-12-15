# 德州扑克牌型判定和摊牌功能说明

## 新增功能

本次更新为德州扑克后端添加了完整的**牌型判定算法**和**自动摊牌结算**功能！

### 功能亮点

✅ **完整的牌型识别**：支持所有 10 种德州扑克牌型
✅ **自动摊牌结算**：河牌阶段后自动判定胜负并分配底池
✅ **多赢家平分**：支持多个玩家同时获胜平分底池
✅ **详细结算信息**：返回获胜者的牌型、描述和最佳五张牌

---

## 支持的牌型（从小到大）

| 等级 | 牌型 | 英文名称 | 示例 |
|------|------|----------|------|
| 1 | 高牌 | High Card | A-K-Q-J-9 |
| 2 | 一对 | One Pair | A-A-K-Q-J |
| 3 | 两对 | Two Pair | A-A-K-K-Q |
| 4 | 三条 | Three of a Kind | A-A-A-K-Q |
| 5 | 顺子 | Straight | A-K-Q-J-10 |
| 6 | 同花 | Flush | ♠A-♠K-♠Q-♠J-♠9 |
| 7 | 葫芦 | Full House | A-A-A-K-K |
| 8 | 四条 | Four of a Kind | A-A-A-A-K |
| 9 | 同花顺 | Straight Flush | ♠10-♠9-♠8-♠7-♠6 |
| 10 | 皇家同花顺 | Royal Flush | ♠A-♠K-♠Q-♠J-♠10 |

---

## 使用示例

### 完整游戏流程

```bash
# 1. 创建牌桌
curl -X POST http://127.0.0.1:5001/api/tables \
  -H "Content-Type: application/json" \
  -d '{"max_players": 6, "small_blind": 10, "big_blind": 20}'

# 保存返回的 table_id

# 2. 添加玩家
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/join \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "chips": 1000}'

curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/join \
  -H "Content-Type: application/json" \
  -d '{"name": "Bob", "chips": 1000}'

# 3. 开始游戏
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/start-hand

# 4. 玩家行动（根据当前玩家依次行动）
curl -X POST http://127.0.0.1:5001/api/tables/TABLE_ID/action \
  -H "Content-Type: application/json" \
  -d '{"player_id": "PLAYER_ID", "action": "call"}'

# ... 继续行动直到 showdown ...

# 5. 查看摊牌结果
curl http://127.0.0.1:5001/api/tables/TABLE_ID/state
```

---

## 摊牌结果格式

当游戏进入 `showdown` 阶段后，状态响应中会包含 `showdown_result` 字段：

```json
{
  "success": true,
  "state": {
    "table_id": "...",
    "stage": "showdown",
    "pot": 0,  // 结算后底池为 0
    "showdown_result": {
      "winners": [
        {
          "player_index": 1,
          "player_id": "player-uuid",
          "player_name": "Bob",
          "winnings": 60,
          "hand": {
            "rank": "High Card",
            "description": "Ace-high",
            "best_five": [
              {"suit": "♦", "suit_en": "diamonds", "rank": "A", "value": 14, "display": "♦A"},
              {"suit": "♥", "suit_en": "hearts", "rank": "Q", "value": 12, "display": "♥Q"},
              {"suit": "♥", "suit_en": "hearts", "rank": "J", "value": 11, "display": "♥J"},
              {"suit": "♣", "suit_en": "clubs", "rank": "10", "value": 10, "display": "♣10"},
              {"suit": "♠", "suit_en": "spades", "rank": "9", "value": 9, "display": "♠9"}
            ]
          }
        }
      ],
      "pot": 60,
      "total_players": 3
    },
    ...
  }
}
```

### 字段说明

- `winners`: 获胜者列表（可能有多个平局获胜者）
  - `player_index`: 玩家在牌桌上的位置
  - `player_id`: 玩家 ID
  - `player_name`: 玩家名字
  - `winnings`: 该玩家赢得的筹码
  - `hand`: 牌型信息
    - `rank`: 牌型等级（如 "Full House"）
    - `description`: 详细描述（如 "Aces full of Kings"）
    - `best_five`: 最佳五张牌的详细信息

- `pot`: 本局底池总额
- `total_players`: 参与摊牌的玩家数量

---

## 特殊情况处理

### 1. 所有其他玩家弃牌

如果只剩一个玩家未弃牌，该玩家直接获胜，不需要亮牌：

```json
{
  "showdown_result": {
    "winners": [{
      "player_name": "Alice",
      "winnings": 100,
      "hand": null,
      "reason": "All other players folded"
    }],
    "pot": 100
  }
}
```

### 2. 多个玩家平分底池

当多个玩家牌型相同时，底池会平分（余数给第一个获胜者）：

```json
{
  "showdown_result": {
    "winners": [
      {
        "player_name": "Alice",
        "winnings": 51,  // 获得余数 1
        "hand": {...}
      },
      {
        "player_name": "Bob",
        "winnings": 50,
        "hand": {...}
      }
    ],
    "pot": 101
  }
}
```

---

## 测试脚本

项目包含一个完整的测试脚本 `test_poker_game.py`，可以模拟完整的游戏流程：

```bash
python test_poker_game.py
```

测试脚本会：
1. 创建牌桌
2. 添加 3 个玩家
3. 开始游戏
4. 自动进行游戏（使用简单策略）
5. 显示摊牌结果
6. 显示最终筹码

---

## 技术实现

### 核心模块

#### 1. HandEvaluator 类 (poker/hand_evaluator.py)

负责牌型判定和比较：

```python
from poker import HandEvaluator

# 评估手牌
result = HandEvaluator.evaluate_hand(hole_cards, community_cards)
# 返回：
# {
#   'hand_rank': 'Full House',
#   'strength': 70000000000015,
#   'best_five': [Card, Card, ...],
#   'description': 'Aces full of Kings'
# }

# 比较两手牌
comparison = HandEvaluator.compare(hand1, hand2)
# 返回: 1 (hand1更大), -1 (hand2更大), 0 (平局)

# 找出赢家
winners = HandEvaluator.find_winners(player_hands)
# 返回: [0, 2] (索引为0和2的玩家获胜)
```

#### 2. Table._perform_showdown() 方法

在 `table.py` 中自动调用，负责：
- 评估所有未弃牌玩家的手牌
- 找出赢家
- 计算每个赢家的奖金
- 分配底池
- 存储结算结果

### 牌型强度算法

使用组合编码方式计算强度，确保：
1. 更高等级的牌型一定更强
2. 相同等级内，按关键牌面大小比较
3. 支持精确到 Kicker（散牌）的比较

```python
# 强度计算公式
strength = hand_rank * (10^10) + 编码后的比较值

# 例如：
# Full House (AAA-KK) = 7 * 10^10 + 14*15^1 + 13*15^0 = 70000000000223
# Full House (AAA-QQ) = 7 * 10^10 + 14*15^1 + 12*15^0 = 70000000000222
```

---

## 当前限制

⚠️ **暂不支持边池（Side Pot）**
- 当前版本只支持主底池结算
- 全下（All-in）的玩家会参与主底池分配
- 未来版本将支持多个边池的复杂情况

⚠️ **简化的结算逻辑**
- 目前假设所有玩家在同一底池中
- 适合大多数标准游戏场景

---

## 下一步计划

1. ✅ ~~实现牌型判定算法~~
2. ✅ ~~实现摊牌自动结算~~
3. 🔲 支持边池（Side Pot）
4. 🔲 添加游戏历史记录
5. 🔲 添加牌局重放功能
6. 🔲 WebSocket 实时推送
7. 🔲 前端界面

---

## 示例输出

运行 `test_poker_game.py` 的示例输出：

```
============================================================
  5. 摊牌结果
============================================================
底池总额: 60
参与玩家: 3

获胜者：

  🏆 Bob 赢得 60 筹码
     牌型: High Card
     描述: Ace-high
     最佳五张: ♦A, ♥Q, ♥J, ♣10, ♠9

============================================================
  6. 最终筹码
============================================================
  Alice: 980 筹码
  Bob: 1040 筹码
  Charlie: 980 筹码
```

---

## 常见问题

**Q: 摊牌结果什么时候生成？**
A: 当游戏从 `river` 阶段进入 `showdown` 阶段时自动生成。

**Q: 如果所有玩家都弃牌会怎样？**
A: 最后一个未弃牌的玩家直接获胜，不需要亮牌。

**Q: 平局怎么处理？**
A: 底池平分，余数给第一个获胜者。

**Q: 可以手动触发摊牌吗？**
A: 不需要，系统会在所有下注轮次完成后自动进行摊牌。

---

## 总结

现在德州扑克后端已经具备完整的游戏逻辑：

✅ 完整的牌桌管理
✅ 玩家加入和筹码管理
✅ 盲注和下注轮次
✅ 自动发牌和阶段推进
✅ **牌型判定和比较**（新）
✅ **自动摊牌结算**（新）
✅ 详细的结算信息返回（新）

可以直接用于构建完整的德州扑克应用！🎲♠️♥️♦️♣️
