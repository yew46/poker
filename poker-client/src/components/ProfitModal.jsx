import { useState } from 'react';
import HandReplayModal from './HandReplayModal';
import './ProfitModal.css';

/**
 * 盈亏统计面板 - GGPoker 风格（需求3：显示正确盈亏）
 */
export default function ProfitModal({ players, handHistory = [], currentPlayerId, onClose }) {
  const [activeTab, setActiveTab] = useState('ledger');
  const [selectedHand, setSelectedHand] = useState(null);
  // 需求3：使用后端提供的 total_buyin 和 profit
  const playersWithProfit = players.map(player => ({
    ...player,
    buyIn: player.total_buyin || 0,
    profit: player.profit || 0
  }));

  // 按盈利排序（从高到低）
  const sortedPlayers = [...playersWithProfit].sort((a, b) => b.profit - a.profit);

  return (
    <div className="profit-modal-overlay" onClick={onClose}>
      <div className="profit-modal-content" onClick={(e) => e.stopPropagation()}>
        {/* 标题 */}
        <div className="profit-modal-header">
          <div>
            <h2 className="profit-modal-title">牌局账本</h2>
            <p className="profit-modal-subtitle">本次牌桌会话的筹码变化</p>
          </div>
          <button onClick={onClose} className="close-button">✕</button>
        </div>

        <div className="profit-tabs">
          <button className={activeTab === 'ledger' ? 'active' : ''} onClick={() => setActiveTab('ledger')}>
            当前盈亏
          </button>
          <button className={activeTab === 'hands' ? 'active' : ''} onClick={() => setActiveTab('hands')}>
            逐手记录 <span>{handHistory.length}</span>
          </button>
        </div>

        {activeTab === 'ledger' ? <div className="profit-table">
          <div className="profit-table-header">
            <div className="col-rank">排名</div>
            <div className="col-player">玩家</div>
            <div className="col-buyin">买入</div>
            <div className="col-chips">当前筹码</div>
            <div className="col-profit">盈亏</div>
          </div>

          <div className="profit-table-body">
            {sortedPlayers.map((player, index) => {
              const isProfit = player.profit > 0;
              const isLoss = player.profit < 0;
              const rankIcon = index === 0 ? '🥇' : index === 1 ? '🥈' : index === 2 ? '🥉' : '';

              return (
                <div key={player.id} className={`profit-table-row ${player.id === currentPlayerId ? 'is-self' : ''}`}>
                  <div className="col-rank">
                    <span className="rank-number">{index + 1}</span>
                    {rankIcon && <span className="rank-icon">{rankIcon}</span>}
                  </div>
                  <div className="col-player">
                    <div className="player-name-cell">{player.name}</div>
                  </div>
                  <div className="col-buyin">
                    <span className="amount">{player.buyIn.toLocaleString()}</span>
                  </div>
                  <div className="col-chips">
                    <span className="amount chips-value">{player.chips.toLocaleString()}</span>
                  </div>
                  <div className="col-profit">
                    <span className={`profit-value ${isProfit ? 'profit-positive' : isLoss ? 'profit-negative' : 'profit-neutral'}`}>
                      {isProfit && '+'}
                      {player.profit.toLocaleString()}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </div> : (
          <div className="hand-ledger">
            {handHistory.length === 0 ? (
              <div className="hand-ledger-empty">
                <strong>还没有已完成的牌局</strong>
                <span>完成第一手牌后，这里会记录每位玩家的盈亏。</span>
              </div>
            ) : [...handHistory].reverse().map((hand) => {
              const myResult = hand.results?.find((result) => result.player_id === currentPlayerId);
              return (
                <article className="hand-ledger-row" key={hand.hand_number}>
                  <div className="hand-ledger-meta">
                    <strong>第 {hand.hand_number} 手</strong>
                    <span>底池 {hand.pot?.toLocaleString()}</span>
                    {myResult && (
                      <b className={myResult.net >= 0 ? 'profit-positive' : 'profit-negative'}>
                        你 {myResult.net >= 0 ? '+' : ''}{myResult.net.toLocaleString()}
                      </b>
                    )}
                    <button className="hand-replay-button" onClick={() => setSelectedHand(hand)}>查看牌局图</button>
                  </div>
                  <div className="hand-ledger-results">
                    {[...(hand.results || [])]
                      .sort((a, b) => b.net - a.net)
                      .map((result) => (
                        <div key={result.player_id}>
                          <span>{result.player_name}</span>
                          <small>投入 {result.invested.toLocaleString()}</small>
                          <strong className={result.net > 0 ? 'profit-positive' : result.net < 0 ? 'profit-negative' : ''}>
                            {result.net > 0 ? '+' : ''}{result.net.toLocaleString()}
                          </strong>
                        </div>
                      ))}
                  </div>
                </article>
              );
            })}
          </div>
        )}

        {/* 统计汇总 */}
        {activeTab === 'ledger' && <div className="profit-summary">
          <div className="summary-item">
            <span className="summary-label">总玩家数</span>
            <span className="summary-value">{players.length}</span>
          </div>
          <div className="summary-item">
            <span className="summary-label">总底池流通</span>
            <span className="summary-value">
              {playersWithProfit.reduce((sum, p) => sum + p.chips, 0).toLocaleString()}
            </span>
          </div>
        </div>}
      </div>
      {selectedHand && <HandReplayModal hand={selectedHand} onClose={() => setSelectedHand(null)} />}
    </div>
  );
}
