import { useEffect, useRef, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import useGameStore from '../store/useGameStore';
import { getSocket, joinTable, leaveTable } from '../utils/websocket';
import PlayerSeat from '../components/PlayerSeat';
import PokerCard from '../components/PokerCard';
import ProfitModal from '../components/ProfitModal';
import ToastContainer from '../components/ToastContainer';
import ChatPanel from '../components/ChatPanel';
import './TablePage.css';

export default function TablePage() {
  const appBuild = __APP_BUILD__;
  const { tableId } = useParams();
  const navigate = useNavigate();
  const { username, playerId, gameState, setGameState, connected, setConnected, seatIndex, isSeated, setTableId, setPlayerId, reset } = useGameStore();

  const [raiseAmount, setRaiseAmount] = useState(0);
  const [buyinAmount, setBuyinAmount] = useState('1000');
  const [showBuyinDialog, setShowBuyinDialog] = useState(false);
  const [showProfitModal, setShowProfitModal] = useState(false);
  const [selectedSeatForBuyin, setSelectedSeatForBuyin] = useState(null);
  const [tableScale, setTableScale] = useState(1);
  const [tableLayout, setTableLayout] = useState('desktop');
  const [tableBaseSize, setTableBaseSize] = useState({ width: 756, height: 504 });
  const [toasts, setToasts] = useState([]);
  const [actionPending, setActionPending] = useState(false);
  const [now, setNow] = useState(Date.now());
  const [chatMessages, setChatMessages] = useState([]);
  const [chatOpen, setChatOpen] = useState(false);
  const [unreadChat, setUnreadChat] = useState(0);
  const [hostPanelOpen, setHostPanelOpen] = useState(false);
  const [preAction, setPreAction] = useState('');
  const [loadError, setLoadError] = useState('');
  const chatOpenRef = useRef(false);

  const showToast = (message, type = 'info') => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts(prev => [...prev, { id, message, type }]);
    setTimeout(() => {
      setToasts(prev => prev.filter(t => t.id !== id));
    }, 2800);
  };

  const removeToast = (id) => {
    setToasts(prev => prev.filter(t => t.id !== id));
  };

  useEffect(() => {
    chatOpenRef.current = chatOpen;
    if (chatOpen) setUnreadChat(0);
  }, [chatOpen]);

  useEffect(() => {
    if (!username || !playerId) {
      navigate('/');
      return;
    }
    setTableId(tableId);

    const socket = getSocket();

    // 加入牌桌并获取最新状态
    const doJoin = () => {
      setConnected(true);
      joinTable(tableId, playerId);
    };

    // 关键修复：socket 是单例，从 Lobby 导航过来时 socket 早已连接
    // 服务器的 'connected' 自定义事件只在首次建立连接时触发一次
    // 如果 socket 已连接，直接调用 doJoin，不依赖事件
    if (socket.connected) {
      doJoin();
    }

    // 监听首次连接（socket 尚未连接时）
    socket.on('connect', doJoin);

    // 监听断线重连
    const handleDisconnect = () => setConnected(false);
    const handleState = (data) => {
      setGameState(data.state);
      setChatMessages(data.state?.chat_messages || []);
    };
    const handleChatMessage = (data) => {
      const message = data.message;
      setChatMessages((items) => (
        items.some((item) => item.id === message.id)
          ? items
          : [...items, message].slice(-100)
      ));
      if (!chatOpenRef.current && message.player_id !== playerId) {
        setUnreadChat((count) => count + 1);
      }
    };
    const handleChatError = (data) => showToast(data.message || '消息发送失败', 'error');
    socket.on('disconnect', handleDisconnect);
    socket.on('table_state_updated', handleState);
    socket.on('chat_message', handleChatMessage);
    socket.on('chat_error', handleChatError);

    const refreshState = () => fetch(`/api/tables/${tableId}/state?player_id=${playerId}`)
      .then(res => res.json())
      .then(data => {
        if (data.success) {
          setLoadError('');
          setGameState(data.state);
          setChatMessages(data.state?.chat_messages || []);
        } else {
          setPlayerId('');
          setTableId(null);
          navigate('/lobby', { replace: true });
        }
      })
      .catch(() => {
        setConnected(false);
        setLoadError('牌局服务器暂时不可用，请稍后重试');
      });

    refreshState();
    // REST fallback makes the table recover even if a proxy temporarily drops
    // WebSocket traffic.
    const refreshTimer = setInterval(refreshState, 10000);

    return () => {
      // 清理事件监听，避免重复注册
      socket.off('connect', doJoin);
      socket.off('disconnect', handleDisconnect);
      socket.off('table_state_updated', handleState);
      socket.off('chat_message', handleChatMessage);
      socket.off('chat_error', handleChatError);
      clearInterval(refreshTimer);
      leaveTable(tableId);
    };
  }, [tableId, playerId, username, navigate, setTableId, setPlayerId, setGameState]);

  // 需要在 useEffect 依赖数组里用到这些变量，必须在 early return 之前声明（避免 TDZ）
  const myPlayer = gameState?.players?.find(p => p.id === playerId) ?? null;
  const isMyTurn = isSeated && (gameState?.current_player?.id === playerId);
  const availableActions = gameState?.available_actions || {};
  const canCheck = availableActions.can_check ?? ((gameState?.current_bet ?? 0) === (myPlayer?.current_bet ?? 0));
  const turnStartedAt = gameState?.turn_started_at ?? null;
  const turnTimeLimit = gameState?.turn_time_limit ?? 30;
  const isHost = gameState?.host_player_id === playerId;
  const callAmount = Math.max(
    0,
    Number(availableActions.call_amount ?? ((gameState?.current_bet ?? 0) - (myPlayer?.current_bet ?? 0))),
  );
  const minimumRaiseTo = Number(
    availableActions.min_raise_to ?? ((gameState?.current_bet ?? 0) + (gameState?.min_raise ?? 0)),
  );
  const maximumRaiseTo = Number(
    availableActions.max_raise_to ?? ((myPlayer?.chips ?? 0) + (myPlayer?.current_bet ?? 0)),
  );
  const potAfterCalling = Math.max(0, Number(gameState?.total_pot ?? 0) + callAmount);
  const potBetOptions = [
    { key: 'third', label: '1/3 池', fraction: 1 / 3 },
    { key: 'half', label: '1/2 池', fraction: 1 / 2 },
    { key: 'two-thirds', label: '2/3 池', fraction: 2 / 3 },
    { key: 'pot', label: '满池', fraction: 1 },
  ].map((option) => {
    const rawTarget = Number(gameState?.current_bet ?? 0) + Math.round(potAfterCalling * option.fraction);
    return {
      ...option,
      amount: Math.max(minimumRaiseTo, Math.min(maximumRaiseTo, rawTarget)),
    };
  });

  useEffect(() => {
    if (isMyTurn && availableActions.min_raise_to) {
      setRaiseAmount(availableActions.min_raise_to);
    }
  }, [isMyTurn, availableActions.min_raise_to]);

  // Display clock only. Turn expiry is enforced by the server.
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(timer);
  }, []);

  // Keep the full table visible across desktop, tablet and phone rotations.
  useEffect(() => {
    const calculateScale = () => {
      const container = document.querySelector('.poker-table-container');
      if (!container) return;

      const viewportWidth = window.innerWidth;
      const viewportHeight = window.innerHeight;
      const isPhonePortrait = viewportWidth <= 600 && viewportHeight > viewportWidth;
      const isCompactLandscape = viewportHeight <= 520 && viewportWidth > viewportHeight;
      const layout = isPhonePortrait ? 'portrait' : isCompactLandscape ? 'landscape' : 'desktop';
      const baseSize = isPhonePortrait
        ? { width: 430, height: 640 }
        : isCompactLandscape
          ? { width: 720, height: 390 }
          : { width: 756, height: 504 };
      // Landscape controls live on the right, so they should not shrink the
      // table vertically. Portrait/desktop controls span the bottom and do.
      const reservedForControls = isCompactLandscape ? 0 : (
        isMyTurn ? (isPhonePortrait ? 184 : 190) : (
          gameState?.stage && !['waiting', 'showdown', 'complete'].includes(gameState.stage)
            ? (isPhonePortrait ? 72 : 56)
            : 0
        )
      );
      const containerWidth = container.clientWidth - (isPhonePortrait ? 14 : 28);
      const containerHeight = container.clientHeight - reservedForControls - 20;
      const tableWidth = baseSize.width;
      const tableHeight = baseSize.height;
      const scaleX = containerWidth / tableWidth;
      const scaleY = containerHeight / tableHeight;
      setTableLayout(layout);
      setTableBaseSize(baseSize);
      setTableScale(Math.max(isPhonePortrait ? 0.62 : 0.5, Math.min(scaleX, scaleY, 1)));
    };

    calculateScale();
    const observer = new ResizeObserver(calculateScale);
    const container = document.querySelector('.poker-table-container');
    if (container) observer.observe(container);
    window.addEventListener('resize', calculateScale);
    return () => {
      observer.disconnect();
      window.removeEventListener('resize', calculateScale);
    };
  }, [isMyTurn, gameState?.stage]);

  const handleAction = async (action, amount = 0) => {
    if (actionPending) return;
    setActionPending(true);
    try {
      const res = await fetch(`/api/tables/${tableId}/action`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          player_id: playerId,
          action,
          amount
        })
      });
      const data = await res.json();
      if (data.success) {
        setGameState(data.state);
      } else {
        showToast(data.error, 'error');
      }
    } catch (error) {
      console.error('Action error:', error);
      showToast('操作失败，请检查连接', 'error');
    } finally {
      setActionPending(false);
    }
  };

  useEffect(() => {
    if (!isMyTurn || !preAction || actionPending) return;
    if (preAction === 'auto_check') {
      if (availableActions.can_check) handleAction('check');
      setPreAction('');
    } else if (preAction === 'check_fold') {
      handleAction(availableActions.can_check ? 'check' : 'fold');
      setPreAction('');
    } else if (preAction === 'call_any') {
      handleAction(availableActions.can_check ? 'check' : 'call');
      setPreAction('');
    }
  }, [isMyTurn, preAction, availableActions.can_check, actionPending]);

  const updateSitOut = async (sittingOut, waitForBigBlind = false) => {
    const response = await fetch(`/api/tables/${tableId}/sit-out`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ player_id: playerId, sitting_out: sittingOut, wait_for_big_blind: waitForBigBlind }),
    });
    const data = await response.json();
    if (data.success) setGameState(data.state);
    else showToast(data.error, 'error');
  };

  const hostControl = async (action, extra = {}) => {
    const response = await fetch(`/api/tables/${tableId}/host-control`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ player_id: playerId, action, ...extra }),
    });
    const data = await response.json();
    if (data.success) setGameState(data.state);
    else showToast(data.error, 'error');
  };

  const endTable = async () => {
    if (!window.confirm('确定结束牌桌吗？聊天、盈亏和手牌记录会立即删除。')) return;
    const response = await fetch(`/api/tables/${tableId}`, {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ player_id: playerId }),
    });
    const data = await response.json();
    if (data.success) {
      setPlayerId('');
      setTableId(null);
      navigate('/lobby', { replace: true });
    } else showToast(data.error, 'error');
  };

  const startHand = async () => {
    try {
      const res = await fetch(`/api/tables/${tableId}/start-hand`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player_id: playerId })
      });
      const data = await res.json();
      if (data.success) {
        setGameState(data.state);
      } else {
        showToast('开始新局失败: ' + data.error, 'error');
      }
    } catch (error) {
      console.error('Start hand error:', error);
      showToast('开始新局失败，请检查连接', 'error');
    }
  };

  // 修复D：点击座位打开买入对话框
  const handleSit = (seatIdx) => {
    setSelectedSeatForBuyin(seatIdx);
    setShowBuyinDialog(true);
  };

  // 修复D：买入并坐下
  const handleBuyinAndSit = async () => {
    if (selectedSeatForBuyin === null) return;
    const amount = Number(buyinAmount);
    if (!Number.isFinite(amount) || amount <= 0) {
      showToast('请输入有效的买入金额', 'error');
      return;
    }

    try {
      const res = await fetch(`/api/tables/${tableId}/sit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          player_id: playerId,
          seat_index: selectedSeatForBuyin,
          buyin_amount: amount
        })
      });
      const data = await res.json();
      if (data.success) {
        showToast(`成功入座，当前筹码：${data.chips}`, 'success');
        setShowBuyinDialog(false);
        setSelectedSeatForBuyin(null);
        // 刷新游戏状态
        const stateRes = await fetch(`/api/tables/${tableId}/state?player_id=${playerId}`);
        const stateData = await stateRes.json();
        if (stateData.success) {
          setGameState(stateData.state);
        }
      } else {
        showToast('入座失败: ' + data.error, 'error');
      }
    } catch (error) {
      console.error('Sit with buyin error:', error);
      showToast('入座失败，请检查连接', 'error');
    }
  };

  // 已入座玩家的追加买入
  const handleAddBuyin = async () => {
    const amount = Number(buyinAmount);
    if (!Number.isFinite(amount) || amount <= 0) {
      showToast('请输入有效的买入金额', 'error');
      return;
    }
    try {
      const res = await fetch(`/api/tables/${tableId}/players/${playerId}/buyin`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ amount })
      });
      const data = await res.json();
      if (data.success) {
        showToast(`买入成功，当前筹码：${data.new_chips}`, 'success');
        setShowBuyinDialog(false);
        // 刷新游戏状态
        const stateRes = await fetch(`/api/tables/${tableId}/state?player_id=${playerId}`);
        const stateData = await stateRes.json();
        if (stateData.success) {
          setGameState(stateData.state);
        }
      } else {
        showToast('买入失败: ' + data.error, 'error');
      }
    } catch (error) {
      console.error('Buyin error:', error);
      showToast('买入失败，请检查连接', 'error');
    }
  };

  const handleStand = async () => {
    try {
      const res = await fetch(`/api/tables/${tableId}/stand`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player_id: playerId })
      });
      const data = await res.json();
      if (data.success) {
        showToast('已离开座位', 'success');
      } else {
        showToast('站起失败: ' + data.error, 'error');
      }
    } catch (error) {
      console.error('Stand error:', error);
      showToast('站起失败，请检查连接', 'error');
    }
  };

  const handleLeaveTable = async () => {
    try {
      const response = await fetch(`/api/tables/${tableId}/leave`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ player_id: playerId }),
      });
      const data = await response.json();
      if (!data.success) {
        showToast(data.error || '离开牌桌失败', 'error');
        return;
      }
      leaveTable(tableId);
      reset();
      navigate('/lobby', { replace: true });
    } catch (error) {
      console.error('Leave table error:', error);
      showToast('离开失败，请检查连接', 'error');
    }
  };

  const copyTableId = async () => {
    try {
      await navigator.clipboard.writeText(tableId);
      showToast('牌桌 ID 已复制到剪贴板', 'success');
    } catch (error) {
      console.error('Copy table id error:', error);
      showToast('复制失败，请手动复制牌桌 ID', 'error');
    }
  };

  const sendChatMessage = (text) => {
    if (!connected) {
      showToast('实时连接恢复后才能发送消息', 'error');
      return;
    }
    getSocket().emit('send_chat_message', {
      table_id: tableId,
      player_id: playerId,
      text,
    });
  };

  if (!gameState) {
    return (
      <div className="table-page loading">
        {loadError ? (
          <div className="load-error-card">
            <strong>无法连接牌局服务器</strong>
            <span>{loadError}</span>
            <button onClick={() => window.location.reload()}>重新连接</button>
            <button className="secondary" onClick={() => navigate('/lobby', { replace: true })}>返回大厅</button>
          </div>
        ) : (
          <>
            <div className="loading-spinner"></div>
            <div className="loading-text">加载中...</div>
          </>
        )}
      </div>
    );
  }

  // 需求0：个人视角 - 玩家永远在底部
  // 计算座位偏移，使自己的座位显示在底部（索引4的位置）
  const mySeatIndex = myPlayer?.seat_index ?? -1;
  const stageLabels = {
    waiting: '等待开局',
    preflop: '翻牌前',
    flop: '翻牌',
    turn: '转牌',
    river: '河牌',
    showdown: '摊牌',
    complete: '本局结束',
  };
  const nextHandIn = gameState.hand_finished_at
    ? Math.max(0, Math.ceil(
      gameState.hand_finished_at + (gameState.next_hand_delay || 5) - now / 1000
    ))
    : null;

  // 按个人视角排列座位，自己始终位于底部。
  const seatCount = gameState.max_players || 9;
  const selfVisualIndex = Math.floor(seatCount / 2);
  const seats = Array.from({ length: seatCount }, (_, i) => {
    let actualSeatIndex;
    if (mySeatIndex >= 0) {
      actualSeatIndex = (mySeatIndex + i - selfVisualIndex + seatCount) % seatCount;
    } else {
      // 观察者模式：不做偏移
      actualSeatIndex = i;
    }

    const player = gameState.players.find(p => p.seat_index === actualSeatIndex);
    return {
      visualIndex: i,           // 视觉位置（0-8）
      actualSeatIndex,          // 真实座位索引
      player
    };
  });

  return (
    <div className={`table-page layout-${tableLayout} ${isMyTurn ? 'has-action-panel' : ''}`}>
      {/* 顶部工具栏 */}
      <div className="top-toolbar">
        <div className="toolbar-left">
          <h1 className="game-title">Paul's Poker Room</h1>
          <div className="game-info">
            <span className="info-badge">盲注 {gameState.small_blind}/{gameState.big_blind}</span>
            <span className="info-badge stage-badge">{stageLabels[gameState.stage] || gameState.stage}</span>
            <span className={`info-badge connection-badge ${connected ? 'online' : 'offline'}`}>
              <span className="connection-dot" />
              {connected ? '实时连接' : '正在重连'}
            </span>
            <span className={`info-badge ${isSeated ? 'seated' : 'observing'}`}>
              {isSeated ? `座位 ${seatIndex}` : '观察中'}
            </span>
            {gameState.paused && <span className="info-badge paused-badge">房主已暂停</span>}
          </div>
        </div>

        <div className="toolbar-right">
          {isHost && <button onClick={() => setHostPanelOpen(true)} className="toolbar-btn host-btn">房主管理</button>}
          <button onClick={() => setChatOpen(true)} className="toolbar-btn chat-btn" aria-label="牌桌聊天">
            <span className="toolbar-icon">✦</span><span className="toolbar-label">聊天</span>
            {unreadChat > 0 && <span className="chat-unread">{Math.min(unreadChat, 99)}</span>}
          </button>
          <button onClick={() => setShowProfitModal(true)} className="toolbar-btn profit-btn" aria-label="牌局账本">
            <span className="toolbar-icon">◫</span><span className="toolbar-label">牌局账本</span>
          </button>
          <button onClick={copyTableId} className="toolbar-btn share-btn" aria-label="分享牌桌">
            <span className="toolbar-icon">↗</span><span className="toolbar-label">分享牌桌</span>
          </button>
          <button onClick={handleLeaveTable} className="toolbar-btn leave-btn" aria-label="离开牌桌">
            <span className="toolbar-icon">×</span><span className="toolbar-label">离开牌桌</span>
          </button>
        </div>
      </div>

      {/* 主牌桌区域 */}
      <div className="poker-table-container">
        <div
          className={`poker-table-wrapper table-${tableLayout}`}
          style={{
            width: `${tableBaseSize.width}px`,
            height: `${tableBaseSize.height}px`,
            transform: `scale(${tableScale})`,
          }}
        >
          <div
            className={`poker-table table-${tableLayout}`}
            style={{ width: `${tableBaseSize.width}px`, height: `${tableBaseSize.height}px` }}
          >
            {/* 桌面背景光效 */}
            <div className="table-glow"></div>

          {/* 中心区域 - 底池和公共牌 */}
          <div className="table-center">
            <div className="table-totals">
              {/* 底池 */}
              <div className="pot-display">
                <div className="pot-label">总底池</div>
                <div className="pot-amount">{gameState.total_pot.toLocaleString()}</div>
              </div>
              {gameState.current_bet > 0 && (
                <div className="current-bet-display">
                  <div className="current-bet-label">当前需跟到</div>
                  <div className="current-bet-amount">{gameState.current_bet.toLocaleString()}</div>
                </div>
              )}
            </div>

            {/* 公共牌 Board — 始终显示底板 */}
            <div className="community-cards-board">
              {gameState.community_cards && gameState.community_cards.length > 0 ? (
                gameState.community_cards.map((card, i) => (
                  <PokerCard
                    key={i}
                    card={card}
                    isFlipped={true}
                    delay={i * 150}
                  />
                ))
              ) : (
                <div className="board-empty-slots">
                  {[0,1,2,3,4].map(i => <div key={i} className="board-slot" />)}
                </div>
              )}
            </div>

            {/* 开始新局按钮 */}
            {isSeated && gameState.stage === 'waiting' && gameState.can_start && !gameState.paused && (
              <button onClick={startHand} className="start-hand-btn">
                开始新一局
              </button>
            )}
            {gameState.stage === 'waiting' && !gameState.can_start && (
              <div className="waiting-notice">至少还需要一位玩家入座</div>
            )}

            {/* 下一局由服务器统一开始，不依赖任何玩家保持在线。 */}
            {isSeated && (gameState.stage === 'showdown' || gameState.stage === 'complete') && (
              <div className="auto-start-notice">
                <div className="countdown-spinner"></div>
                <span>{gameState.auto_next_hand ? `${nextHandIn ?? 0} 秒后开始下一局` : '等待房主开始下一局'}</span>
              </div>
            )}
          </div>

          {/* 9个座位 - 圆形布局（需求0：个人视角）*/}
          {seats.map(({ visualIndex, actualSeatIndex, player }) => {
            // 使用视觉索引计算位置，座位4在底部中心
            const angle = ((visualIndex - selfVisualIndex) * (360 / seatCount)) + 90;
            const radiusX = tableLayout === 'portrait' ? 41 : 45;
            const radiusY = tableLayout === 'portrait' ? 43 : tableLayout === 'landscape' ? 42 : 45;
            const x = 50 + radiusX * Math.cos(angle * Math.PI / 180);
            const y = 50 + radiusY * Math.sin(angle * Math.PI / 180);
            // Put every bet on a dedicated ring outside the community-card
            // board. A fixed inward distance could cross the board on crowded
            // 6-9 handed phone layouts.
            const betRadiusX = tableLayout === 'portrait' ? 38 : 33;
            const betRadiusY = tableLayout === 'portrait' ? 20 : 24;
            const isSelfBet = tableLayout === 'portrait' && player?.id === playerId;
            const betTargetX = isSelfBet
              ? 70
              : 50 + betRadiusX * Math.cos(angle * Math.PI / 180);
            const betTargetY = isSelfBet
              ? 68
              : 50 + betRadiusY * Math.sin(angle * Math.PI / 180);
            const betShiftX = (betTargetX - x) * tableBaseSize.width / 100;
            const betShiftY = (betTargetY - y) * tableBaseSize.height / 100;

            // 修复问题2：如果当前玩家已经坐下，禁用其他座位
            const isDisabled = isSeated && mySeatIndex !== actualSeatIndex && !player;

            return (
              <div
                key={visualIndex}
                className="seat-position"
                style={{
                  left: `${x}%`,
                  top: `${y}%`,
                  transform: 'translate(-50%, -50%)'
                }}
              >
                {player?.current_bet > 0 && (
                  <div
                    className={`table-bet-marker ${player.all_in ? 'is-all-in' : ''}`}
                    style={{
                      '--bet-shift-x': `${betShiftX}px`,
                      '--bet-shift-y': `${betShiftY}px`,
                    }}
                    aria-label={`${player.name} 本轮下注 ${player.current_bet}`}
                  >
                    <span className="bet-chip-stack" aria-hidden="true"><i /><i /><i /></span>
                    <span className="bet-marker-copy">
                      <small>{player.all_in ? 'ALL IN' : '本轮下注'}</small>
                      <strong>{player.current_bet.toLocaleString()}</strong>
                    </span>
                  </div>
                )}
                <PlayerSeat
                  seatIndex={actualSeatIndex}
                  player={player}
                  isCurrentPlayer={player?.is_current}
                  isSelf={player?.id === playerId}
                  gameStage={gameState?.stage}
                  isDisabled={isDisabled}
                  turnStartedAt={player?.is_current ? turnStartedAt : null}
                  turnTimeLimit={turnTimeLimit}
                  onSit={() => handleSit(actualSeatIndex)}
                  onStand={handleStand}
                  onBuyin={() => {
                    setSelectedSeatForBuyin(null);
                    setShowBuyinDialog(true);
                  }}
                />
              </div>
            );
          })}

          {/* Showdown 结果 */}
          {gameState.showdown_result && (
            <div className="showdown-result">
              <h3 className="showdown-title">🏆 摊牌结果</h3>
              <div className="showdown-pots">
                {gameState.showdown_result.pots.map((pot, i) => (
                  <div key={i} className="pot-result">
                    <div className="pot-header">
                      <span className="pot-type">
                        {pot.type === 'main' ? '主池' : pot.type === 'return' ? '未匹配返还' : `边池 ${i}`}
                      </span>
                      <span className="pot-value">{pot.amount}</span>
                    </div>
                    <div className="pot-winners">
                      {pot.winners.map((winner, j) => (
                        <div key={j} className="winner-item">
                          <div className="winner-name">
                            {pot.type === 'return' ? '↩' : '🏆'} {winner.player_name}
                            <span className="win-amount">
                              {pot.type === 'return' ? '返还' : '获得'} {winner.winnings}
                              {pot.type !== 'return' && Number.isFinite(winner.net_winnings) && (
                                <small>
                                  本池净变化 {winner.net_winnings >= 0 ? '+' : ''}{winner.net_winnings}
                                </small>
                              )}
                            </span>
                          </div>
                          {winner.hand && (
                            <div className="winner-hand">
                              {winner.hand.rank} - {winner.hand.description}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
          </div>
        </div>
      </div>

      {/* 操作按钮区域 */}
      {isSeated && myPlayer && !myPlayer.folded && !myPlayer.all_in && isMyTurn && (
        <div className="action-panel">
          <div className="action-panel-inner">
            <div className="action-panel-header">
              <div className="action-prompt">
                <span className="action-live-dot" />
                轮到你行动
              </div>
              <div className="action-context">
                <span>总底池 <strong>{gameState.total_pot.toLocaleString()}</strong></span>
                <span className={callAmount > 0 ? 'needs-call' : ''}>
                  {callAmount > 0 ? '需要跟注' : '可以过牌'}
                  <strong>{callAmount > 0 ? callAmount.toLocaleString() : '0'}</strong>
                </span>
              </div>
            </div>
            <div className="preset-control-row">
              <span className="preset-control-label">快捷加注</span>
              <div className="pot-bet-presets" aria-label="底池比例快捷下注">
                {potBetOptions.map((option) => (
                  <button
                    key={option.key}
                    type="button"
                    className={raiseAmount === option.amount ? 'active' : ''}
                    onClick={() => setRaiseAmount(option.amount)}
                    disabled={actionPending || !availableActions.can_raise}
                    title={`${option.label}，加注到 ${option.amount}`}
                  >
                    <span>{option.label}</span>
                    <strong>{option.amount.toLocaleString()}</strong>
                  </button>
                ))}
              </div>
            </div>
            <div className="action-buttons">
              <button
                onClick={() => handleAction('fold')}
                className="action-button fold-btn"
                disabled={actionPending}
              >
                弃牌
              </button>

              {canCheck ? (
                <button
                  onClick={() => handleAction('check')}
                  className="action-button check-btn"
                  disabled={actionPending}
                >
                  过牌
                </button>
              ) : (
                <button
                  onClick={() => handleAction('call')}
                  className="action-button call-btn"
                  disabled={actionPending}
                >
                  跟注 ({availableActions.call_amount ?? gameState.current_bet - (myPlayer.current_bet || 0)})
                </button>
              )}

              <button
                onClick={() => handleAction('all_in')}
                className="action-button allin-btn"
                disabled={actionPending || !availableActions.can_all_in}
              >
                全下
              </button>

              <div className="raise-controls">
                <input
                  type="number"
                  value={raiseAmount}
                  onChange={(e) => setRaiseAmount(Number(e.target.value))}
                  className="raise-input"
                  placeholder="加注金额"
                  min={availableActions.min_raise_to ?? gameState.current_bet + gameState.min_raise}
                  max={availableActions.max_raise_to}
                  disabled={actionPending || !availableActions.can_raise}
                />
                <button
                  onClick={() => handleAction('raise', raiseAmount)}
                  className="action-button raise-btn"
                  disabled={actionPending || !availableActions.can_raise}
                >
                  加注到 {Number(raiseAmount || 0).toLocaleString()}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {isSeated && myPlayer && !isMyTurn && gameState.stage !== 'waiting' && gameState.stage !== 'showdown' && (
        <div className="preaction-panel">
          <span>预选操作</span>
          {[
            ['auto_check', '自动过牌'],
            ['check_fold', '过牌 / 弃牌'],
            ['call_any', '跟任何下注'],
          ].map(([value, label]) => (
            <button key={value} className={preAction === value ? 'active' : ''} onClick={() => setPreAction(preAction === value ? '' : value)}>
              {label}
            </button>
          ))}
        </div>
      )}

      {isSeated && myPlayer && (
        <div className="seat-status-controls">
          <button onClick={() => {
            setSelectedSeatForBuyin(null);
            setShowBuyinDialog(true);
          }}>买入</button>
          {myPlayer.sitting_out || myPlayer.waiting_for_big_blind ? (
            <>
              <span>{myPlayer.waiting_for_big_blind ? '正在等待大盲' : '已坐出'}</span>
              <button onClick={() => updateSitOut(false, false)}>立即加入</button>
              <button onClick={() => updateSitOut(false, true)}>等大盲加入</button>
            </>
          ) : <button onClick={() => updateSitOut(true)}>暂时坐出</button>}
          <span>Time Bank {myPlayer.time_bank_seconds ?? 0}s</span>
        </div>
      )}

      {/* 买入对话框（修复D：区分入座买入和追加买入）*/}
      {showBuyinDialog && (
        <div className="modal-overlay" onClick={() => {
          setShowBuyinDialog(false);
          setSelectedSeatForBuyin(null);
        }}>
          <div className="modal-content buyin-modal" onClick={(e) => e.stopPropagation()}>
            <h3 className="modal-title">
              💵 {selectedSeatForBuyin !== null ? '买入并入座' : '追加买入'}
            </h3>
            <div className="modal-body">
              <label className="input-label">买入金额</label>
              <input
                type="number"
                value={buyinAmount}
                onChange={(e) => setBuyinAmount(e.target.value)}
                className="modal-input"
                min={gameState?.min_buyin || gameState?.big_blind || 100}
                step="100"
                inputMode="numeric"
              />
              <div className="modal-hint">
                最低买入 {gameState?.min_buyin || gameState?.big_blind || 100} · 无最高限制
              </div>
              <div className="buyin-guidance">
                <span>i</span>
                <p>不再自动补充筹码。特殊筹码调整由房主在管理面板中完成。</p>
              </div>
            </div>
            <div className="modal-actions">
              <button
                onClick={selectedSeatForBuyin !== null ? handleBuyinAndSit : handleAddBuyin}
                className="modal-btn confirm-btn"
                disabled={!buyinAmount || Number(buyinAmount) <= 0}
              >
                {selectedSeatForBuyin !== null ? '确认入座' : '确认买入'}
              </button>
              <button onClick={() => {
                setShowBuyinDialog(false);
                setSelectedSeatForBuyin(null);
              }} className="modal-btn cancel-btn">
                取消
              </button>
            </div>
          </div>
        </div>
      )}

      {/* 盈亏统计面板 */}
      {showProfitModal && (
          <ProfitModal
            players={gameState.players}
            handHistory={gameState.hand_history || []}
            currentPlayerId={playerId}
            onClose={() => setShowProfitModal(false)}
          />
        )}

      <ChatPanel
        open={chatOpen}
        messages={chatMessages}
        playerId={playerId}
        onClose={() => setChatOpen(false)}
        onSend={sendChatMessage}
      />

      {hostPanelOpen && (
        <div className="modal-overlay" onClick={() => setHostPanelOpen(false)}>
          <section className="modal-content host-control-modal" onClick={(event) => event.stopPropagation()}>
            <h3>房主管理</h3>
            <div className="host-quick-actions">
              <button onClick={() => hostControl(gameState.paused ? 'resume' : 'pause')}>{gameState.paused ? '恢复游戏' : '暂停游戏'}</button>
              <button onClick={() => hostControl(gameState.locked ? 'unlock' : 'lock')}>{gameState.locked ? '解锁牌桌' : '锁定牌桌'}</button>
              <button onClick={() => hostControl('auto_next', { enabled: !gameState.auto_next_hand })}>
                自动下一局：{gameState.auto_next_hand ? '开' : '关'}
              </button>
              <button onClick={() => hostControl('start_next')}>手动开始下一局</button>
              <button className="danger" onClick={endTable}>结束牌桌并清除记录</button>
            </div>
            <div className="host-player-list">
              {gameState.players.filter((player) => player.id !== playerId).map((player) => (
                <div key={player.id}>
                  <span><strong>{player.name}</strong><small>{player.chips} 筹码</small></span>
                  <button onClick={() => {
                    const chips = window.prompt(`将 ${player.name} 的筹码调整为`, player.chips);
                    if (chips !== null) hostControl('adjust_chips', { target_player_id: player.id, chips: Number(chips) });
                  }}>调筹码</button>
                  <button className="danger" onClick={() => hostControl('kick', { target_player_id: player.id })}>踢出</button>
                </div>
              ))}
            </div>
            <button className="modal-btn cancel-btn" onClick={() => setHostPanelOpen(false)}>关闭</button>
          </section>
        </div>
      )}

      <div className="version-watermark">{appBuild}</div>
      <ToastContainer toasts={toasts} onRemove={removeToast} />
    </div>
  );
}
