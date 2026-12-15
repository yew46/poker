import { useEffect, useRef, useState } from 'react';
import './ChatPanel.css';

export default function ChatPanel({ open, messages, playerId, onClose, onSend }) {
  const [draft, setDraft] = useState('');
  const endRef = useRef(null);

  useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [open, messages]);

  const submit = (event) => {
    event.preventDefault();
    const text = draft.trim();
    if (!text) return;
    onSend(text);
    setDraft('');
  };

  return (
    <>
      {open && <button className="chat-backdrop" aria-label="关闭聊天" onClick={onClose} />}
      <aside className={`chat-panel ${open ? 'open' : ''}`} aria-hidden={!open}>
        <header className="chat-header">
          <div>
            <span className="chat-live-dot" />
            <strong>牌桌聊天</strong>
            <small>{messages.length} 条消息</small>
          </div>
          <button onClick={onClose} aria-label="关闭聊天">×</button>
        </header>

        <div className="chat-messages">
          {messages.length === 0 ? (
            <div className="chat-empty">
              <span>♣</span>
              <strong>和牌友打个招呼</strong>
              <small>消息会保留在当前牌桌会话中。</small>
            </div>
          ) : messages.map((message) => (
            <div
              className={`chat-message ${message.player_id === playerId ? 'self' : ''}`}
              key={message.id}
            >
              <div className="chat-message-meta">
                <strong>{message.player_name}</strong>
                <span>
                  {new Date(message.created_at * 1000).toLocaleTimeString([], {
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </span>
              </div>
              <p>{message.text}</p>
            </div>
          ))}
          <div ref={endRef} />
        </div>

        <form className="chat-compose" onSubmit={submit}>
          <textarea
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === 'Enter' && !event.shiftKey) {
                event.preventDefault();
                submit(event);
              }
            }}
            placeholder="输入消息…"
            maxLength={300}
            rows={2}
          />
          <div>
            <span>{draft.length}/300 · Enter 发送</span>
            <button type="submit" disabled={!draft.trim()}>发送</button>
          </div>
        </form>
      </aside>
    </>
  );
}
