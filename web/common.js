// Shared: live state over server-sent events, small helpers.
export function live(onState) {
  let es;
  const connect = () => {
    es = new EventSource('/api/stream');
    es.onmessage = (m) => onState(JSON.parse(m.data));
    es.onerror = () => { es.close(); setTimeout(connect, 1500); };
  };
  connect();
}
export async function post(url, body = {}) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  return r.json();
}
export const $ = (s) => document.querySelector(s);
export function esc(s) { return String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c])); }
export function badge(st) {
  const scripted = /SCRIPTED/.test(st.badge || '');
  return `<span class="badge ${scripted ? 'scripted' : ''}"><span class="dot"></span>${esc(st.badge)}</span>`;
}
let lastNotified = null;
export function notify(key, title, body) {
  if (key === lastNotified) return;
  lastNotified = key;
  const t = document.querySelector('.toast');
  if (t) { t.textContent = `${title} · ${body}`; t.style.display = 'block'; setTimeout(() => (t.style.display = 'none'), 5000); }
  try { if (window.Notification && Notification.permission === 'granted' && window.top === window) new Notification(title, { body }); } catch (e) {}
  try { navigator.vibrate && navigator.vibrate([120, 60, 120]); } catch (e) {}
}
