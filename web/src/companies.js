// Companies that official records name as makers in a country. Alphabetical, never ranked, and never fed into a tier.
import { day, esc } from './text.js';

export const KIND = { official: 'Official record', proxy: 'Indirect evidence', announcement: 'Announcement' };
const FEW = 12; // more than this folds away

export const NOTE = 'Being named does not show that a plant is running now, how much it makes, or who owns the company.';
export const BASIS = 'The sources are EMA documents (biological active substances only), WHO’s prequalification lists, US medicine labels, Brazil’s GMP certificates, the medicine registers of Singapore, Azerbaijan, Moldova, Ukraine and Colombia, the licence lists of Ghana and Rwanda, and single records found by hand, such as papers and company reports. Where a register does not say what a firm does, the firm is shown as indirect evidence and may only release batches. US labels rarely name who makes the active ingredient. Some firms listed may only pack. Makers that sell only at home are mostly missing.';

// The products a record names, as links to it.
export const products = (m) => `${m.examples.map(([p, url]) => `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(p)}</a>`).join(', ')}${m.products > m.examples.length ? ` and ${m.products - m.examples.length} more` : ''}`;

// Figures are the company's own words. They are never compared, added up or ranked.
export function capacity(tax, c, item, axes) {
  const mine = (c.capacity ?? []).filter((r) => (!item || r.item === item) && (!axes || axes.includes(r.axis)));
  if (!mine.length) return '';
  return `<h4>Capacity, in the company’s own words</h4><ul class="capacity">${mine.map((r) => `<li><strong>${esc(r.company)}</strong>: “${esc(r.quote)}”. ${item ? '' : `${esc(tax.modalities[r.item].label)}, `}${esc(tax.modality_axes[r.axis])}.
    <span class="cite"><a href="${esc(r.record_url)}" target="_blank" rel="noopener">Company report</a>, data as of ${esc(day(r.record_date))}</span></li>`).join('')}</ul>
    <p class="muted">Not checked independently. A quote may cover one plant, not the company’s total. Most companies publish no figure or have not been searched yet.</p>`;
}

// `item` and `axes` narrow the list to one modality and the stages on show.
export function companyList(atlas, c, { item = null, axes = null } = {}) {
  const { taxonomy: tax, sources } = atlas;
  const mine = (c.companies ?? []).map((x) => ({ ...x, makes: x.makes.filter((m) => (!item || m.item === item) && (!axes || axes.includes(m.axis))) })).filter((x) => x.makes.length);
  if (!mine.length) return `<p class="muted">No company named in our sources${item ? ' for this choice' : ''}. That is a gap in the sources, not a finding about the country.</p>${capacity(tax, c, item, axes)}`;
  const used = [...new Set(mine.flatMap((x) => x.makes.map((m) => m.source_id)))];
  const rows = mine.map((x) => `<tr><th scope="row"><button class="link" data-firm="${esc(x.name)}">${esc(x.name)}</button></th><td>${x.makes.map((m) => `<div>${item ? '' : `${esc(tax.modalities[m.item].label)}, `}${esc(tax.modality_axes[m.axis])}: ${products(m)} <span class="muted">${KIND[m.evidence_class]}</span></div>`).join('')}</td></tr>`).join('');
  const table = `<div class="scroll"><table class="makers"><thead><tr><th scope="col">Company</th><th scope="col">Named as a maker of</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  const count = `${mine.length} compan${mine.length === 1 ? 'y' : 'ies'} named`;
  return `${mine.length > FEW ? `<details><summary>${count}, A to Z</summary>${table}</details>` : table}
    <p class="muted">${NOTE}</p><details><summary class="muted">What these sources cover</summary><p class="muted">${BASIS}</p></details>
    <p class="cite">${used.map((id) => `<a href="${esc(sources[id].url)}" target="_blank" rel="noopener">${esc(sources[id].name)}</a>, data as of ${esc(day(sources[id].data_as_of))}`).join('; ')}</p>${capacity(tax, c, item, axes)}`;
}
