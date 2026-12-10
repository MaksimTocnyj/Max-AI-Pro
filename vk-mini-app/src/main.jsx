import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import bridge from '@vkontakte/vk-bridge';
import './style.css';

function App() {
  const [ready, setReady] = useState(false);
  const [messages, setMessages] = useState([{ role: 'assistant', content: 'Привет! Я Max AI. Чем займёмся?' }]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const launchParams = useMemo(() => Object.fromEntries(new URLSearchParams(window.location.search).entries()), []);

  useEffect(() => {
    bridge.send('VKWebAppInit').then(() => setReady(true)).catch(() => setReady(true));
  }, []);

  async function sendMessage(event) {
    event?.preventDefault();
    const text = input.trim();
    if (!text || busy) return;
    setInput('');
    setError('');
    setMessages(old => [...old, { role: 'user', content: text }]);
    setBusy(true);
    try {
      const base = (import.meta.env.VITE_MAX_AI_API_URL || '').replace(/\/$/, '');
      if (!base) throw new Error('Не настроен адрес Max AI API');
      const response = await fetch(base + '/v1/vk/chat', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ launch_params: launchParams, message: text })
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || 'Не удалось получить ответ');
      setMessages(old => [...old, { role: 'assistant', content: data.answer }]);
    } catch (e) {
      setError(e.message || 'Ошибка соединения');
    } finally { setBusy(false); }
  }

  return <main className="shell">
    <header><div className="logo">M</div><div><h1>Max AI</h1><p>Твой интеллектуальный помощник</p></div><span className="status">{ready ? '● онлайн' : '○ запуск'}</span></header>
    <section className="messages">{messages.map((m, i) => <article key={i} className={'msg ' + m.role}><div>{m.content}</div></article>)}{busy && <article className="msg assistant"><div className="typing">Max AI думает…</div></article>}</section>
    {error && <div className="error">{error}</div>}
    <form onSubmit={sendMessage}><textarea value={input} onChange={e => setInput(e.target.value)} placeholder="Напиши Max AI…" rows="1" disabled={busy}/><button disabled={busy || !input.trim()} aria-label="Отправить">➤</button></form>
    <footer>Max AI · единое ИИ-ядро</footer>
  </main>;
}
createRoot(document.getElementById('root')).render(<App />);
