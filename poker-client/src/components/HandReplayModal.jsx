import { useMemo, useState } from 'react';
import './HandReplayModal.css';

const suitSymbols = { hearts: '♥', diamonds: '♦', clubs: '♣', spades: '♠' };
const rankLabels = { 14: 'A', 13: 'K', 12: 'Q', 11: 'J' };

function MiniCard({ card }) {
  if (!card) return <span className="replay-card empty" />;
  const suit = card.suit?.toLowerCase();
  const rank = rankLabels[card.rank] || card.rank;
  return <span className={`replay-card ${suit}`}>{rank}<i>{suitSymbols[suit] || card.suit}</i></span>;
}

export default function HandReplayModal({ hand, onClose }) {
  const actions = hand?.actions || [];
  const [step, setStep] = useState(Math.max(0, actions.length - 1));
  const snapshot = actions[step] || {
    community_cards: hand?.community_cards || [],
    players: hand?.results || [],
    pot: hand?.pot || 0,
    label: '本手结算',
  };
  const resultByPlayer = useMemo(
    () => Object.fromEntries((hand?.results || []).map((result) => [result.player_id, result])),
    [hand],
  );

  return (
    <div className="replay-overlay" onClick={onClose}>
      <section className="replay-modal" onClick={(event) => event.stopPropagation()}>
        <header>
          <div><small>HAND SNAPSHOT</small><h2>第 {hand.hand_number} 手牌局图</h2></div>
          <button onClick={onClose}>✕</button>
        </header>

        <div className="replay-table">
          <div className="replay-board">
            <span>底池 <strong>{snapshot.pot?.toLocaleString()}</strong></span>
            <div>{[0, 1, 2, 3, 4].map((index) => <MiniCard key={index} card={snapshot.community_cards?.[index]} />)}</div>
          </div>
          {(snapshot.players || []).map((player, index) => {
            const count = snapshot.players.length;
            const angle = (index * 360 / count) + 90;
            const result = resultByPlayer[player.player_id];
            return (
              <div
                className={`replay-player ${player.folded ? 'folded' : ''}`}
                key={player.player_id}
                style={{
                  left: `${50 + 42 * Math.cos(angle * Math.PI / 180)}%`,
                  top: `${50 + 40 * Math.sin(angle * Math.PI / 180)}%`,
                }}
              >
                <strong>{player.player_name}</strong>
                <span>{player.chips?.toLocaleString()} 筹码</span>
                {player.current_bet > 0 && <b>本街 {player.current_bet}</b>}
                {step === actions.length - 1 && result?.hand && (
                  <div className="replay-hole-cards">{result.hand.map((card, cardIndex) => <MiniCard key={cardIndex} card={card} />)}</div>
                )}
              </div>
            );
          })}
        </div>

        <div className="replay-caption">
          <strong>{snapshot.player_name ? `${snapshot.player_name} · ` : ''}{snapshot.label}</strong>
          <span>{snapshot.stage || 'showdown'} · 步骤 {actions.length ? step + 1 : 1}/{Math.max(actions.length, 1)}</span>
        </div>
        {actions.length > 0 && (
          <div className="replay-controls">
            <button onClick={() => setStep(0)} disabled={step === 0}>最前</button>
            <button onClick={() => setStep((value) => Math.max(0, value - 1))} disabled={step === 0}>← 上一步</button>
            <input type="range" min="0" max={actions.length - 1} value={step} onChange={(event) => setStep(Number(event.target.value))} />
            <button onClick={() => setStep((value) => Math.min(actions.length - 1, value + 1))} disabled={step === actions.length - 1}>下一步 →</button>
            <button onClick={() => setStep(actions.length - 1)} disabled={step === actions.length - 1}>最后</button>
          </div>
        )}
        <div className="replay-log">
          {actions.map((action, index) => (
            <button key={`${action.sequence}-${index}`} className={step === index ? 'active' : ''} onClick={() => setStep(index)}>
              <span>{index + 1}</span>
              <strong>{action.player_name || '牌桌'}</strong>
              <em>{action.label}</em>
              <b>底池 {action.pot}</b>
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
