// Shared: live state over server-sent events, helpers, icons.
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
export const COLORS = { mum: '#f4b13f', rahim: '#2f8a74', nadia: '#8f83ea', sara: '#ee6a8c' };
export function av(p, cls = '') {
  return `<div class="av ${cls}" style="background:${COLORS[p.id] || '#999'}">${esc((p.name || '?')[0])}</div>`;
}
const P = 'fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"';
export const ICON = {
  home: `<svg class="ico" viewBox="0 0 24 24" ${P}><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/></svg>`,
  clock: `<svg class="ico" viewBox="0 0 24 24" ${P}><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>`,
  people: `<svg class="ico" viewBox="0 0 24 24" ${P}><circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"/><circle cx="17.5" cy="9" r="2.5"/><path d="M16.5 14.2c2.6.2 4.4 2 5 4.8"/></svg>`,
  gear: `<svg class="ico" viewBox="0 0 24 24" ${P}><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>`,
  bell: `<svg class="ico" viewBox="0 0 24 24" ${P}><path d="M6 8a6 6 0 1 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/></svg>`,
  key: `<svg class="ico" viewBox="0 0 24 24" ${P}><circle cx="7.5" cy="15.5" r="4.5"/><path d="M10.7 12.3L21 2M17 6l3 3M14 9l2 2"/></svg>`,
  pin: `<svg class="ico" viewBox="0 0 24 24" ${P}><path d="M12 21s-7-6.1-7-11.5a7 7 0 1 1 14 0C19 14.9 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/></svg>`,
  sun: `<svg class="ico" viewBox="0 0 24 24" ${P}><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>`,
  shield: `<svg class="ico" viewBox="0 0 24 24" ${P}><path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.5 4.5-5"/></svg>`,
  pause: `<svg class="ico" viewBox="0 0 24 24" ${P}><rect x="6" y="5" width="4" height="14" rx="1.5"/><rect x="14" y="5" width="4" height="14" rx="1.5"/></svg>`,
};
let lastNotified = null;
export function notify(key, title, body, color = '#f4b13f') {
  if (key === lastNotified) return;
  lastNotified = key;
  const t = document.querySelector('.toast');
  if (t) {
    t.innerHTML = `<div class="av" style="background:${color}">☕</div><div><b>${esc(title)}</b><br>${esc(body)}</div>`;
    t.style.display = 'flex'; setTimeout(() => (t.style.display = 'none'), 6000);
  }
  try {
    if (window.Notification && Notification.permission === 'granted' && window.top === window) new Notification(title, { body });
  } catch (e) {}
  try { navigator.vibrate && navigator.vibrate([120, 60, 120]); } catch (e) {}
}
export function source(st) {
  const scripted = /SCRIPTED/.test(st.badge || '');
  return `<div class="src ${scripted ? 'scripted' : ''}"><span class="live"></span><span>${esc(st.badge)}</span></div>`;
}
export function dayChart(st) {
  const u = st.hours_usual || [], t = st.hours_today || [];
  const max = Math.max(1, ...u.slice(0, 19), ...t.slice(0, 19)) * 1.05;
  const nowH = st.now ? ((parseInt(st.now) - 4 + 24) % 24) : -1;
  const hours = [...Array(19).keys()]; // 04:00 -> 22:00
  return `<div class="chart">${hours.map(h => `<div class="bar ${h === nowH ? 'now' : ''}" title="${String((h + 4) % 24).padStart(2, '0')}:00">
      <div class="u" style="height:${(u[h] || 0) / max * 100}%"></div>
      <div class="t" style="height:${h <= nowH ? (t[h] || 0) / max * 100 : 0}%"></div></div>`).join('')}</div>
    <div class="axis"><span>4am</span><span>8am</span><span>noon</span><span>4pm</span><span>8pm</span></div>
    <div class="legend"><span><i style="background:var(--orange)"></i>today</span><span><i style="background:#f6e7c6"></i>her usual day</span></div>`;
}
