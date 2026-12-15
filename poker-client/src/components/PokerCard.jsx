import { useState, useEffect } from 'react';
import './PokerCard.css';

/**
 * 精致的扑克牌组件
 * 支持翻牌动画
 */
export default function PokerCard({ card, isFlipped = false, delay = 0, showBack = false }) {
  const [shouldFlip, setShouldFlip] = useState(!isFlipped);

  useEffect(() => {
    if (isFlipped) {
      const timer = setTimeout(() => {
        setShouldFlip(false);
      }, delay);
      return () => clearTimeout(timer);
    }
  }, [isFlipped, delay]);

  if (!card && !showBack) return null;

  const isRed = card?.suit_en === 'hearts' || card?.suit_en === 'diamonds';

  // 花色符号映射
  const suitSymbols = {
    'hearts': '♥',
    'diamonds': '♦',
    'clubs': '♣',
    'spades': '♠'
  };

  return (
    <div className={`poker-card-container ${shouldFlip || showBack ? 'flipped' : ''}`}>
      <div className="poker-card-inner">
        {/* 正面 */}
        <div className={`poker-card poker-card-front ${isRed ? 'red' : 'black'}`}>
          <div className="poker-card-corner top-left">
            <div className="rank">{card?.rank}</div>
            <div className="suit">{suitSymbols[card?.suit_en]}</div>
          </div>
          <div className="poker-card-center">
            <div className="suit-large">{suitSymbols[card?.suit_en]}</div>
          </div>
          <div className="poker-card-corner bottom-right">
            <div className="rank">{card?.rank}</div>
            <div className="suit">{suitSymbols[card?.suit_en]}</div>
          </div>
        </div>

        {/* 背面 */}
        <div className="poker-card poker-card-back">
          <div className="card-back-pattern"></div>
        </div>
      </div>
    </div>
  );
}
