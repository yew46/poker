import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import useGameStore from '../store/useGameStore';
import './UsernamePage.css';

export default function UsernamePage() {
  const [name, setName] = useState('');
  const { username, playerId, tableId, setUsername } = useGameStore();
  const navigate = useNavigate();

  useEffect(() => {
    if (!username) return;
    navigate(playerId && tableId ? `/table/${tableId}` : '/lobby', { replace: true });
  }, [username, playerId, tableId, navigate]);

  const handleSubmit = (event) => {
    event.preventDefault();
    const cleanName = name.trim().slice(0, 18);
    if (!cleanName) return;
    setUsername(cleanName);
    navigate('/lobby');
  };

  return (
    <main className="entry-page">
      <div className="entry-ambient entry-ambient-one" />
      <div className="entry-ambient entry-ambient-two" />

      <section className="entry-shell">
        <div className="entry-brand">
          <div className="entry-mark" aria-hidden="true">
            <span>♠</span><span>♥</span>
          </div>
          <p className="entry-eyebrow">PRIVATE TABLE · LIVE PLAY</p>
          <h1>Paul’s<br />Poker Room</h1>
          <p className="entry-copy">
            和朋友实时入座、连续开局。服务器统一掌控发牌、行动计时与底池结算。
          </p>
          <div className="entry-features">
            <span>实时同步</span>
            <span>自动续局</span>
            <span>边池结算</span>
          </div>
        </div>

        <form className="entry-card" onSubmit={handleSubmit}>
          <div className="entry-card-suits" aria-hidden="true">♣ · ♦ · ♥ · ♠</div>
          <h2>进入牌局</h2>
          <p>设置一个桌上显示的名字</p>
          <label htmlFor="player-name">玩家昵称</label>
          <input
            id="player-name"
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="例如：Kevin"
            maxLength={18}
            autoComplete="nickname"
            autoFocus
          />
          <div className="entry-input-meta">
            <span>最多 18 个字符</span>
            <span>{name.trim().length}/18</span>
          </div>
          <button type="submit" disabled={!name.trim()}>
            进入大厅 <span aria-hidden="true">→</span>
          </button>
          <p className="entry-footnote">无需注册。会话仅保存在当前设备。</p>
        </form>
      </section>
    </main>
  );
}
