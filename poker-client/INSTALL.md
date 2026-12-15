# 德州扑克前端安装指南

## 前提条件

你需要先安装 Node.js 和 npm。

### macOS 安装 Node.js

#### 方法 1: 使用 Homebrew（推荐）

```bash
# 如果还没有 Homebrew，先安装它
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 安装 Node.js
brew install node
```

#### 方法 2: 使用官方安装包

访问 https://nodejs.org/ 下载并安装 LTS 版本（推荐 v18 或 v20）

### 验证安装

```bash
node --version  # 应显示 v18.x.x 或更高版本
npm --version   # 应显示 9.x.x 或更高版本
```

## 安装步骤

### 1. 进入项目目录

```bash
cd /Users/kevin/Desktop/poker/poker-client
```

### 2. 安装依赖

```bash
npm install
```

这将安装以下包：
- React 18
- React Router DOM
- Socket.IO Client
- Zustand
- Vite
- TailwindCSS

### 3. 启动开发服务器

```bash
npm run dev
```

前端将在 **http://localhost:3000** 启动

## 启动完整应用

需要同时运行后端和前端：

### 终端 1 - 后端服务器

```bash
cd /Users/kevin/Desktop/poker
python app.py
```

后端运行在 **http://127.0.0.1:5001**

### 终端 2 - 前端服务器

```bash
cd /Users/kevin/Desktop/poker/poker-client
npm run dev
```

前端运行在 **http://localhost:3000**

## 开始游戏

1. 打开浏览器访问 **http://localhost:3000**
2. 输入用户名
3. 点击"创建牌桌并开始游戏"
4. 邀请朋友访问相同的牌桌链接

## 项目结构

```
poker-client/
├── src/
│   ├── pages/
│   │   ├── UsernamePage.jsx    # 用户名输入页
│   │   ├── LobbyPage.jsx       # 大厅页（创建牌桌）
│   │   └── TablePage.jsx       # 游戏牌桌页
│   ├── store/
│   │   └── useGameStore.js     # Zustand 全局状态
│   ├── utils/
│   │   └── websocket.js        # WebSocket 连接工具
│   ├── App.jsx                 # 主应用组件
│   ├── main.jsx                # React 入口
│   └── index.css               # 全局样式
├── package.json
├── vite.config.js
├── tailwind.config.js
└── index.html
```

## 功能特性

✅ 用户名输入（无需注册）
✅ 创建牌桌并自定义盲注
✅ 实时 WebSocket 通信
✅ 完整的德州扑克游戏界面
✅ 支持所有玩家行动（Fold/Check/Call/Raise/All-in）
✅ 实时显示公共牌和玩家手牌
✅ 多底池（边池）支持
✅ 摊牌结果显示
✅ 响应式设计

## 常见问题

### 问题：npm install 很慢

使用国内镜像：
```bash
npm config set registry https://registry.npmmirror.com
npm install
```

### 问题：端口被占用

修改 vite.config.js 中的端口：
```js
server: {
  port: 3001,  // 改为其他端口
  ...
}
```

### 问题：WebSocket 连接失败

确保：
1. Flask 后端正在运行
2. 后端地址正确（在 src/utils/websocket.js 中）
3. 防火墙未阻止连接

## 技术支持

如有问题，请检查：
1. Node.js 版本是否 >= 18
2. 后端服务器是否运行在 5001 端口
3. 浏览器控制台是否有错误信息

祝游戏愉快！🎲♠️♥️♦️♣️
