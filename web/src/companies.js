// Companies that official records name as makers in a country. Alphabetical, never ranked, and never fed into a tier.
import { day, esc } from './text.js';

const KIND = { official: 'Official record', proxy: 'Indirect evidence', announcement: 'Announcement' };
const FEW = 12; // more than this folds away

const NOTE = 'Being named does not show that a plant is running now, how much it makes, or who owns the company. The sources are EMA documents (biological active substances only), WHO’s prequalification lists and US medicine labels. US labels rarely name who makes the active ingredient. Some firms listed may only pack. Makers that sell only at home are mostly missing.';

// `item` and `axes` narrow the list to one modality and the stages on show.
export function companyList(atlas, c, { item = null, axes = null } = {}) {
  const { taxonomy: tax, sources } = atlas;
  const mine = (c.companies ?? []).map((x) => ({ ...x, makes: x.makes.filter((m) => (!item || m.item === item) && (!axes || axes.includes(m.axis))) })).filter((x) => x.makes.length);
  if (!mine.length) return `<p class="muted">No company named in our sources${item ? ' for this choice' : ''}. That is a gap in the sources, not a finding about the country.</p>`;
  const used = [...new Set(mine.flatMap((x) => x.makes.map((m) => m.source_id)))];
  const rows = mine.map((x) => `<tr><th scope="row">${esc(x.name)}</th><td>${x.makes.map((m) => `<div>${item ? '' : `${esc(tax.modalities[m.item].label)}, `}${esc(tax.modality_axes[m.axis])}: ${m.examples.map(([p, url]) => `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(p)}</a>`).join(', ')}${m.products > m.examples.length ? ` and ${m.products - m.examples.length} more` : ''} <span class="muted">${KIND[m.evidence_class]}</span></div>`).join('')}</td></tr>`).join('');
  const table = `<div class="scroll"><table class="makers"><thead><tr><th scope="col">Company</th><th scope="col">Named as a maker of</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  const count = `${mine.length} compan${mine.length === 1 ? 'y' : 'ies'} named`;
  return `${mine.length > FEW ? `<details><summary>${count}, A to Z</summary>${table}</details>` : table}
    <p class="muted">${NOTE}</p>
    <p class="cite">${used.map((id) => `<a href="${esc(sources[id].url)}" target="_blank" rel="noopener">${esc(sources[id].name)}</a>, data as of ${esc(day(sources[id].data_as_of))}`).join('; ')}</p>`;
}
