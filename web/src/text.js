// The doubt over a band, in the words shown beside it. Provisional outranks borderline.
export const doubt = (o) => (o?.provisional ? ', provisional' : o?.borderline ? ', borderline' : '');

// Opens a filled-in issue on GitHub. Nothing is sent until the reader submits it there, and issues are public.
export const report = (subject, about = []) => `https://github.com/sojellymon/biocapability-atlas/issues/new?${new URLSearchParams({
  title: `Problem: ${subject}`,
  body: `**What looks wrong, or is missing?**\n\n\n**A public source that shows it, if you have one**\n\n\n---\n${[`About: ${subject}`, ...about].join('\n')}`,
})}`;
export const reportLink = (subject, about, text = 'Report a problem') => `<a href="${esc(report(subject, about))}" target="_blank" rel="noopener">${text}<span class="unseen"> with ${esc(subject)}, on GitHub</span></a>`;
// Every spreadsheet, zipped. Built by pipelines/download.py.
export const DOWNLOAD = `${import.meta.env.BASE_URL}data/download/biocapability-atlas.zip?v=${__DATA_VERSION__.download}`;
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`);
// The stages a modality can have: an active ingredient has no drug product stage. Treatment questions always apply.
export const stagesOf = (tax, dim, item) => {
  const axes = dim === 'modality' ? tax.modality_axes : tax.treatment_axes;
  const own = dim === 'modality' && tax.modalities[item]?.stages;
  return own ? Object.fromEntries(Object.entries(axes).filter(([a]) => own.includes(a))) : axes;
};

// 2026-12-31 -> 31 Dec 2026; 2026-12 -> Dec 2026; anything else is left alone
export const day = (s) => {
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(s ?? '');
  return m ? new Date(Date.UTC(m[1], m[2] - 1, m[3] ?? 1)).toLocaleDateString('en-GB', { day: m[3] ? 'numeric' : undefined, month: 'short', year: 'numeric', timeZone: 'UTC' }) : (s ?? '');
};

// One move of an Overview band, with its cause in plain words.
const CAUSE = { evidence: 'This site found more or better evidence. That does not show a change in the country', figures: 'The figures behind it changed', rules: 'The rules for bands changed' };
export function moveText(bands, m) {
  const name = (b) => bands[b] ?? 'not enough evidence';
  return `${m.from === null ? `Gained a band, ${name(m.to)}` : m.to === null ? `Lost its band, ${name(m.from)}` : `Moved from ${name(m.from)} to ${name(m.to)}`}, noted ${day(m.date)}. ${CAUSE[m.kind]}${m.figures.length ? ` (${m.figures.join('; ')})` : ''}.`;
}
