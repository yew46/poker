import { create } from 'zustand';

const storedUsername = localStorage.getItem('poker_username') || '';
const storedPlayerId = localStorage.getItem('poker_player_id') || '';
const storedTableId = localStorage.getItem('poker_table_id') || null;

const useGameStore = create((set) => ({
  // 用户信息
  username: storedUsername,
  playerId: storedPlayerId,

  // 牌桌信息
  tableId: storedTableId,
  gameState: null,

  // 座位状态
  seatIndex: -1,  // -1 表示未坐下（观察者模式）
  isSeated: false,

  // WebSocket连接状态
  connected: false,

  // Actions
  setUsername: (username) => {
    localStorage.setItem('poker_username', username);
    set({ username });
  },

  setPlayerId: (playerId) => {
    localStorage.setItem('poker_player_id', playerId);
    set({ playerId });
  },

  setTableId: (tableId) => {
    if (tableId) {
      localStorage.setItem('poker_table_id', tableId);
    } else {
      localStorage.removeItem('poker_table_id');
    }
    set({ tableId });
  },

  setGameState: (gameState) => {
    if (!gameState) return;
    const previous = useGameStore.getState().gameState;
    if (
      previous?.table_id === gameState.table_id &&
      Number.isFinite(previous?.revision) &&
      Number.isFinite(gameState?.revision) &&
      gameState.revision < previous.revision
    ) {
      return;
    }
    // 更新座位状态
    const { playerId } = useGameStore.getState();
    const myPlayer = gameState?.players?.find(p => p.id === playerId);
    const seatIndex = myPlayer?.seat_index ?? -1;
    const isSeated = seatIndex >= 0;

    set({ gameState, seatIndex, isSeated });
  },

  setConnected: (connected) => set({ connected }),

  reset: () => {
    localStorage.removeItem('poker_player_id');
    localStorage.removeItem('poker_table_id');
    set({ playerId: '', tableId: null, gameState: null, seatIndex: -1, isSeated: false });
  },
}));

export default useGameStore;
