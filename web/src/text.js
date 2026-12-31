// Opens a filled-in issue on GitHub. Nothing is sent until the reader submits it there, and issues are public.
export const report = (subject, about = []) => `https://github.com/sojellymon/biocapability-atlas/issues/new?${new URLSearchParams({
  title: `Problem: ${subject}`,
  body: `**What looks wrong, or is missing?**\n\n\n**A public source that shows it, if you have one**\n\n\n---\n${[`About: ${subject}`, ...about].join('\n')}`,
})}`;
export const reportLink = (subject, about, text = 'Report a problem') => `<a href="${esc(report(subject, about))}" target="_blank" rel="noopener">${text}<span class="unseen"> with ${esc(subject)}, on GitHub</span></a>`;
// Every spreadsheet, zipped. Built by pipelines/download.py.
export const DOWNLOAD = `${import.meta.env.BASE_URL}data/download/biocapability-atlas.zip?v=${__DATA_VERSION__.download}`;
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`);
// 2026-12-31 -> 31 Dec 2026; 2026-12 -> Dec 2026; anything else is left alone
export const day = (s) => {
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(s ?? '');
  return m ? new Date(Date.UTC(m[1], m[2] - 1, m[3] ?? 1)).toLocaleDateString('en-GB', { day: m[3] ? 'numeric' : undefined, month: 'short', year: 'numeric', timeZone: 'UTC' }) : (s ?? '');
};
