# 德州扑克 React 前端

这是一个完整的德州扑克网页客户端，使用 React + Vite + TailwindCSS + WebSocket 构建。

## 安装 Node.js

在运行项目前，你需要先安装 Node.js：

### macOS 安装方式：

1. **使用 Homebrew**（推荐）:
```bash
brew install node
```

2. **使用官方安装包**:
访问 https://nodejs.org/ 下载并安装 LTS 版本

安装完成后验证：
```bash
node --version
npm --version
```

## 安装项目依赖

```bash
cd poker-client
npm install
```

## 启动开发服务器

```bash
npm run dev
```

服务器将在 http://localhost:3000 启动

## 确保后端服务器运行

在另一个终端窗口，确保 Flask 后端正在运行：

```bash
cd ..
python app.py
```

后端应该在 http://127.0.0.1:5001 运行

## 使用方法

1. 访问 http://localhost:3000
2. 输入用户名
3. 创建或加入牌桌
4. 开始游戏！

## 项目结构

```
poker-client/
├── src/
│   ├── pages/          # 页面组件
│   ├── components/     # UI 组件
│   ├── store/          # Zustand 状态管理
│   ├── utils/          # WebSocket 等工具
│   ├── App.jsx         # 主应用组件
│   └── main.jsx        # 入口文件
├── package.json
└── vite.config.js
```

## 技术栈

- **React 18** - UI 框架
- **Vite** - 构建工具
- **TailwindCSS** - CSS 框架
- **React Router** - 路由管理
- **Zustand** - 状态管理
- **Socket.IO Client** - WebSocket 通信

## 注意事项

- 前端默认连接到 http://127.0.0.1:5001 的后端
- WebSocket 自动重连
- 用户名存储在 localStorage
