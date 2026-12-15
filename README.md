# Poker

多人实时德州扑克网站，包含 Flask-SocketIO 服务端、React/Vite 客户端和服务器权威牌局状态机。

## 已实现的核心功能

- 服务器权威发牌、盲注、四条街、边池、全下跑牌与自动连续开局
- 每手完整行动日志及底池快照，牌局账本内可逐步骤查看图形化牌局
- SQLite 保存仍在进行的牌桌；结束/删除牌桌会一并删除聊天、盈亏和手牌历史
- 房主暂停/恢复、锁桌、踢出玩家、调整筹码、控制自动或手动下一局
- 坐出、立即返回或等待大盲返回
- 30 秒基础行动时间和 60 秒 Time Bank（每次自动启用 15 秒）
- 自动过牌、过牌/弃牌、跟任何下注三种预选操作
- 最低买入、无上限追加买入；筹码调整由房主管理
- 实时聊天、断线重连和当前牌桌盈亏统计

## 本地运行

后端：

```bash
cd /Users/kevin/Desktop/poker
python app.py
```

前端：

```bash
cd /Users/kevin/Desktop/poker/poker-client
npm install
npm run dev
```

浏览器访问 `http://localhost:3000`。

默认数据库为项目根目录的 `poker_data.db`。可通过 `POKER_DB_PATH` 环境变量修改位置。

## 验证

```bash
cd /Users/kevin/Desktop/poker
pytest

cd poker-client
npm run build
```

自动化测试还覆盖行动日志、Time Bank、房主权限、买入规则、坐出/自动补充和 SQLite 快照的恢复与删除。
