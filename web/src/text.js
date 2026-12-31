export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`);
// 2026-12-31 -> 31 Dec 2026; 2026-12 -> Dec 2026; anything else is left alone
export const day = (s) => {
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(s ?? '');
  return m ? new Date(Date.UTC(m[1], m[2] - 1, m[3] ?? 1)).toLocaleDateString('en-GB', { day: m[3] ? 'numeric' : undefined, month: 'short', year: 'numeric', timeZone: 'UTC' }) : (s ?? '');
};
