import { io } from 'socket.io-client';

// 从环境变量读取 WebSocket URL
// 开发环境: http://localhost:5001
// 生产环境: https://your-domain.com
const SOCKET_URL = import.meta.env.DEV
  ? (import.meta.env.VITE_SOCKET_URL || 'http://localhost:5001')
  : window.location.origin;

let socket = null;

export const initSocket = () => {
  if (!socket) {
    socket = io(SOCKET_URL, {
      transports: ['websocket', 'polling'],
      reconnection: true,
      reconnectionAttempts: Infinity,
      reconnectionDelay: 1000,
      reconnectionDelayMax: 5000,
      timeout: 10000,
    });
  }
  return socket;
};

export const getSocket = () => {
  if (!socket) {
    return initSocket();
  }
  return socket;
};

export const disconnectSocket = () => {
  if (socket) {
    socket.disconnect();
    socket = null;
  }
};

export const joinTable = (tableId, playerId) => {
  const sock = getSocket();
  sock.emit('join_table', { table_id: tableId, player_id: playerId });
};

export const leaveTable = (tableId) => {
  const sock = getSocket();
  sock.emit('leave_table', { table_id: tableId });
};
