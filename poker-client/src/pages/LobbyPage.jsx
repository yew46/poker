import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import useGameStore from '../store/useGameStore';
import ToastContainer from '../components/ToastContainer';
import './LobbyPage.css';

function getDeviceToken() {
  let token = localStorage.getItem('poker_device_token');
  if (!token) {
    token = `device_${crypto.randomUUID?.() || `${Date.now()}_${Math.random()}`}`;
    localStorage.setItem('poker_device_token', token);
  }
  return token;
}

const stageLabels = {
  waiting: '等待玩家',
  preflop: '翻牌前',
  flop: '翻牌',
  turn: '转牌',
  river: '河牌',
  showdown: '摊牌',
  complete: '本局结束',
};

export default function LobbyPage() {
  const appBuild = __APP_BUILD__;
  const { username, playerId, tableId, setTableId, setPlayerId } = useGameStore();
  const navigate = useNavigate();
  const [smallBlind, setSmallBlind] = useState('5');
  const [bigBlind, setBigBlind] = useState('10');
  const [maxPlayers, setMaxPlayers] = useState(9);
  const [minBuyin, setMinBuyin] = useState('200');
  const [loading, setLoading] = useState(false);
  const [joinTableId, setJoinTableId] = useState('');
  const [availableTables, setAvailableTables] = useState([]);
  const [toasts, setToasts] = useState([]);

  const showToast = (message, type = 'info') => {
    const id = `${Date.now()}-${Math.random()}`;
    setToasts((items) => [...items, { id, message, type }]);
    setTimeout(() => setToasts((items) => items.filter((item) => item.id !== id)), 3000);
  };

  const fetchTables = async () => {
    try {
      const response = await fetch('/api/tables');
      const data = await response.json();
      if (data.success) setAvailableTables(data.tables || []);
    } catch {
      showToast('无法连接服务器，正在重试', 'error');
    }
  };

  useEffect(() => {
    if (playerId && tableId) {
      navigate(`/table/${tableId}`, { replace: true });
      return undefined;
    }
    fetchTables();
    const timer = setInterval(fetchTables, 5000);
    return () => clearInterval(timer);
  }, [playerId, tableId, navigate]);

  const enterTable = async (targetTableId) => {
    const response = await fetch(`/api/tables/${targetTableId}/join`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: username,
        chips: 0,
        device_token: getDeviceToken(),
      }),
    });
    const data = await response.json();
    if (data.success) {
      setTableId(targetTableId);
      setPlayerId(data.player_id);
      navigate(`/table/${targetTableId}`);
      return;
    }
    if (data.existing_table_id && data.existing_player_id) {
      setTableId(data.existing_table_id);
      setPlayerId(data.existing_player_id);
      navigate(`/table/${data.existing_table_id}`);
      return;
    }
    throw new Error(data.error || '加入牌桌失败');
  };

  const createTable = async () => {
    const smallBlindValue = Number(smallBlind);
    const bigBlindValue = Number(bigBlind);
    const minBuyinValue = Number(minBuyin);
    if (![smallBlindValue, bigBlindValue, minBuyinValue].every((value) => Number.isFinite(value) && value > 0)) {
      showToast('请填写有效的盲注和最低买入', 'error');
      return;
    }
    if (bigBlindValue <= smallBlindValue) {
      showToast('大盲必须高于小盲', 'error');
      return;
    }
    if (minBuyinValue < bigBlindValue) {
      showToast('最低买入不能低于大盲', 'error');
      return;
    }
    setLoading(true);
    try {
      const response = await fetch('/api/tables', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          max_players: maxPlayers,
          small_blind: smallBlindValue,
          big_blind: bigBlindValue,
          min_buyin: minBuyinValue,
        }),
      });
      const data = await response.json();
      if (!data.success) throw new Error(data.error || '创建牌桌失败');
      await enterTable(data.table_id);
    } catch (error) {
      showToast(error.message || '无法连接服务器', 'error');
    } finally {
      setLoading(false);
    }
  };

  const joinTable = async (targetTableId) => {
    setLoading(true);
    try {
      await enterTable(targetTableId);
    } catch (error) {
      showToast(error.message || '加入牌桌失败', 'error');
    } finally {
      setLoading(false);
    }
  };

  const joinById = () => {
    const cleanId = joinTableId.trim();
    if (!cleanId) {
      showToast('请输入牌桌 ID', 'error');
      return;
    }
    joinTable(cleanId);
  };

  return (
    <main className="lobby-page">
      <header className="lobby-header">
        <div className="lobby-logo">
          <span className="lobby-logo-mark">♠</span>
          <div><strong>Paul’s Poker Room</strong><small>LIVE HOLD’EM</small></div>
        </div>
        <div className="lobby-user">
          <span className="lobby-presence" />
          <div><small>当前玩家</small><strong>{username}</strong></div>
        </div>
      </header>

      <section className="lobby-hero">
        <div>
          <p className="lobby-kicker">PAUL’S PRIVATE POKER CLUB</p>
          <h1>Find Your Table</h1>
          <p>进入私人牌桌，或为今晚的牌局开一张新桌。</p>
        </div>
        <div className="club-note">
          <span>MEMBERS’ ROOM</span>
          <strong>No-Limit Hold’em</strong>
          <small>Private tables · Live play</small>
        </div>
      </section>

      <section className="lobby-layout">
        <article className="lobby-panel create-panel">
          <div className="panel-heading">
            <span className="panel-number">01</span>
            <div><h2>开设私人牌桌</h2><p>设定盲注，邀请牌友入席</p></div>
          </div>

          <div className="lobby-fields">
            <div className="blind-fields">
              <label>
                <span>小盲</span>
                <input type="number" min="1" value={smallBlind} onChange={(e) => setSmallBlind(e.target.value)} />
              </label>
              <label>
                <span>大盲</span>
                <input type="number" min="2" value={bigBlind} onChange={(e) => setBigBlind(e.target.value)} />
              </label>
            </div>
            <div className="club-settings">
              <label>
                <span>牌桌人数</span>
                <select value={maxPlayers} onChange={(e) => setMaxPlayers(Number(e.target.value))}>
                  {[2, 3, 4, 5, 6, 7, 8, 9].map((count) => (
                    <option key={count} value={count}>{count} 人桌</option>
                  ))}
                </select>
              </label>
              <label>
                <span>最低买入</span>
                <input type="number" min={Number(bigBlind) || 1} value={minBuyin} onChange={(e) => setMinBuyin(e.target.value)} />
              </label>
            </div>
          </div>

          <div className="rule-preview">
            <span>NLH</span>
            <strong>{smallBlind}/{bigBlind}</strong>
            <small>最低买入 {minBuyin || '—'} · 无上限</small>
          </div>
          <button className="lobby-primary" onClick={createTable} disabled={loading}>
            {loading ? '正在准备牌桌…' : '创建并进入'} <span>→</span>
          </button>
        </article>

        <article className="lobby-panel tables-panel">
          <div className="panel-heading">
            <span className="panel-number">02</span>
            <div><h2>Table Board</h2><p>{availableTables.length} 张私人桌开放中</p></div>
            <button className="refresh-button" onClick={fetchTables} aria-label="刷新牌桌">↻</button>
          </div>

          <div className="join-by-id">
            <input
              value={joinTableId}
              onChange={(e) => setJoinTableId(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && joinById()}
              placeholder="粘贴牌桌 ID"
            />
            <button onClick={joinById} disabled={loading}>加入</button>
          </div>

          <div className="table-list">
            {availableTables.length === 0 ? (
              <div className="empty-tables">
                <span>♧</span>
                <strong>大厅暂时很安静</strong>
                <p>创建第一张牌桌，邀请朋友入座。</p>
              </div>
            ) : availableTables.map((table) => (
              <button
                key={table.table_id}
                className="club-table-row"
                onClick={() => joinTable(table.table_id)}
                disabled={loading}
              >
                <span className={`table-status ${table.stage}`} />
                <span className="table-identity">
                  <strong>{table.table_id.slice(0, 6).toUpperCase()}</strong>
                  <small>PRIVATE TABLE</small>
                </span>
                <span className="table-game"><small>游戏</small><strong>NLH</strong></span>
                <span className="table-stakes"><small>盲注</small><strong>{table.small_blind}/{table.big_blind}</strong></span>
                <span className="table-buyin"><small>最低买入</small><strong>{table.min_buyin}+</strong></span>
                <span className="table-seats"><small>座位</small><strong>{table.player_count}/{table.max_players}</strong></span>
                <span className={`table-stage ${table.stage}`}>{table.locked ? '已锁桌' : (stageLabels[table.stage] || table.stage)}</span>
                <span className="table-enter">进入</span>
              </button>
            ))}
          </div>
        </article>
      </section>

      <footer className="lobby-footer">
        <span>服务器权威发牌 · 30 秒行动计时 · 自动连续开局</span>
        <span>{appBuild}</span>
      </footer>
      <ToastContainer toasts={toasts} onRemove={(id) => setToasts((items) => items.filter((item) => item.id !== id))} />
    </main>
  );
}
