import { useState, useEffect } from 'react';
import PokerCard from './PokerCard';
import './PlayerSeat.css';

export default function PlayerSeat({
  seatIndex,
  player,
  isCurrentPlayer,
  isSelf,
  onSit,
  gameStage,
  isDisabled,
  turnStartedAt,
  turnTimeLimit,
  onStand,
  onBuyin,
}) {
  const [timeLeft, setTimeLeft] = useState(null);

  useEffect(() => {
    if (!isCurrentPlayer || !turnStartedAt || !turnTimeLimit) {
      setTimeLeft(null);
      return;
    }
    const update = () => {
      const elapsed = Date.now() / 1000 - turnStartedAt;
      const remaining = Math.max(0, turnTimeLimit - elapsed);
      setTimeLeft(remaining);
    };
    update();
    const interval = setInterval(update, 100);
    return () => clearInterval(interval);
  }, [isCurrentPlayer, turnStartedAt, turnTimeLimit]);

  const isEmpty = !player;

  const getAvatarInitial = (name) => name?.charAt(0).toUpperCase() || '?';

  const getAvatarColor = (name) => {
    if (!name) return '#4b5563';
    const colors = [
      '#c0392b', '#e67e22', '#27ae60', '#2980b9',
      '#8e44ad', '#e91e8c', '#00838f', '#d35400',
    ];
    return colors[name.charCodeAt(0) % colors.length];
  };

  const timerPct = (timeLeft !== null && turnTimeLimit) ? timeLeft / turnTimeLimit : 1;
  const r = 22;
  const circumference = 2 * Math.PI * r;
  const timerColor = timeLeft !== null
    ? (timeLeft < 10 ? '#ef4444' : timeLeft < 20 ? '#f59e0b' : '#10b981')
    : '#10b981';

  return (
    <div className={[
      'player-seat',
      isSelf ? 'seat-self' : '',
      isCurrentPlayer ? 'active-turn' : '',
      player?.folded ? 'seat-folded' : '',
    ].filter(Boolean).join(' ')}>
      {isEmpty ? (
        <button
          onClick={onSit}
          className={`seat-empty-card${isDisabled ? ' disabled' : ''}`}
          disabled={isDisabled}
          title={isDisabled ? '你已入座' : '点击入座'}
        >
          <div className="empty-plus">+</div>
          <div className="empty-label">座位 {seatIndex + 1}</div>
          <div className="empty-sub">{isDisabled ? '已入座' : '点击入座'}</div>
        </button>
      ) : (
        <div className="seat-occupied-card">
          {isCurrentPlayer && <div className="active-glow-ring" />}

          {/* Role badges */}
          <div className="seat-role-badges">
            {player.is_dealer && <span className="role-badge badge-d">D</span>}
            {player.is_small_blind && <span className="role-badge badge-sb">SB</span>}
            {player.is_big_blind && <span className="role-badge badge-bb">BB</span>}
          </div>

          {/* Avatar + timer ring */}
          <div className="seat-avatar-wrap">
            <div
              className="seat-avatar"
              style={{ background: getAvatarColor(player.name) }}
            >
              {getAvatarInitial(player.name)}
            </div>
            {isCurrentPlayer && timeLeft !== null && (
              <>
                <svg className="timer-svg" viewBox="0 0 52 52">
                  <circle
                    cx="26" cy="26" r={r}
                    fill="none"
                    stroke="rgba(255,255,255,0.1)"
                    strokeWidth="3"
                  />
                  <circle
                    cx="26" cy="26" r={r}
                    fill="none"
                    stroke={timerColor}
                    strokeWidth="3"
                    strokeDasharray={`${timerPct * circumference} ${circumference}`}
                    strokeLinecap="round"
                    transform="rotate(-90 26 26)"
                    style={{ transition: 'stroke-dasharray 0.1s linear, stroke 0.3s' }}
                  />
                </svg>
                <div className="timer-number" style={{ color: timerColor }}>
                  {Math.ceil(timeLeft)}
                </div>
              </>
            )}
          </div>

          {/* Name + chips */}
          <div className="seat-info">
            <div className="seat-name">
              {player.name}
              {isSelf && <span className="seat-self-dot">●</span>}
              {!player.connected && <span className="seat-offline" title="暂时离线">离线</span>}
            </div>
            <div className="seat-chips">{player.chips.toLocaleString()}</div>
          </div>

          {/* Status */}
          {(player.all_in || player.folded) && (
            <div className="seat-status-row">
              {player.all_in && <span className="seat-status badge-allin">ALL IN</span>}
              {player.folded && <span className="seat-status badge-fold">FOLD</span>}
            </div>
          )}

          {/* Hand cards */}
          {player.hand && player.hand.length > 0 &&
            (isSelf || ((gameStage === 'showdown' || gameStage === 'complete') && !player.folded)) && (
              <div className="seat-cards">
                {player.hand.map((card, i) => (
                  <PokerCard key={i} card={card} isFlipped={true} delay={i * 200} />
                ))}
              </div>
            )}
          {(!player.hand || player.hand.length === 0) && player.hand_count > 0 && !player.folded && (
            <div className="seat-cards seat-card-backs">
              {Array.from({ length: player.hand_count }).map((_, i) => (
                <PokerCard key={i} showBack />
              ))}
            </div>
          )}

          {isSelf && (
            <div className="seat-self-actions">
              <button onClick={onBuyin}>买入</button>
              <button onClick={onStand}>站起</button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
