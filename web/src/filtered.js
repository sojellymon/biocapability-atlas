// What a reader can do with a filtered list: see it on the globe, compare it, or take the rows away.
import { day, esc } from './text.js';

export const OUTSIDE = '#f6efe6'; // countries the filters leave out. Paler than "no evidence", and always named in the key

const cell = (v) => { const s = String(v ?? ''); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
export const toCsv = (rows) => `\ufeff${rows.map((r) => r.map(cell).join(',')).join('\r\n')}\r\n`; // the mark at the start lets Excel read accents

// The same columns as countries.csv in the full download, and each stage's grade when the list is about one modality.
// Regulator and treatment wording stays out, because WHO's terms do not clearly let us pass its lists on.
export function filteredRows(atlas, rows, modality) {
  const { taxonomy: tax, sources } = atlas, asOf = (id) => sources[id]?.data_as_of ?? '';
  const stages = modality ? Object.entries(tax.modality_axes).filter(([a]) => tax.modalities[modality].stages?.includes(a) ?? true) : [];
  const head = ['iso3', 'country', 'region', 'overview_band', 'band_is_provisional', 'band_is_borderline', 'band_as_of', 'open_trials', 'trials_data_as_of', 'us_registered_sites', 'sites_data_as_of',
    ...stages.map(([, label]) => `${tax.modalities[modality].label}: ${label}`), 'credit'];
  return [head, ...rows.map(([iso3, c]) => [
    iso3, c.name, c.region, tax.overview.bands[c.overview?.band] ?? 'Not enough evidence', c.overview?.provisional ? 'yes' : '', c.overview?.borderline ? 'yes' : '', atlas.built_at.slice(0, 10), c.trials?.total ?? '', asOf('ctgov'), c.decrs?.sites ?? '', asOf('fda_decrs'),
    ...stages.map(([a]) => tax.tiers[c.cells?.[`modality/${modality}/${a}`]?.tier]?.label ?? 'Not assessed'), 'BioCapability Atlas (CC BY-NC 4.0). Trials: ClinicalTrials.gov. Sites: US FDA',
  ])];
}

export function save(name, text) {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }));
  const a = Object.assign(document.createElement('a'), { href: url, download: name });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// The row of buttons under the filters.
export function renderUse(el, { count, most, byRegulator, globe }, { onGlobe, onCompare, onSave }) {
  el.hidden = !count;
  if (!count) return;
  const those = count === 1 ? 'this country' : `these ${count}`;
  el.innerHTML = `${globe ? `<button data-use="globe">Show ${count === 1 ? 'it' : 'them'} on the globe</button>` : ''} ${count > 1 && count <= most ? `<button data-use="compare">Compare ${those}</button>` : ''}
    ${byRegulator ? '<span class="muted">A list chosen by WHO status cannot be downloaded, because WHO’s terms do not clearly let us pass it on.</span>' : '<button data-use="save">Download these rows</button>'}`;
  for (const [k, f] of Object.entries({ globe: onGlobe, compare: onCompare, save: onSave })) el.querySelector(`[data-use=${k}]`)?.addEventListener('click', f);
}

// In the key, while only a filtered list is coloured.
export const narrowKey = (out) => `<li><i style="background-color:${OUTSIDE}"></i>Outside your filters (${out})</li>`;
export const narrowNote = (n, on) => `<p class="narrowed">Only the ${n} ${n === 1 ? 'country' : 'countries'} that match your filters ${n === 1 ? 'is' : 'are'} coloured. ${esc(on.join('; '))}. <button class="link" id="widen">Show all</button></p>`;
export const fileName = (atlas) => `biocapability-atlas-list-${day(atlas.built_at.slice(0, 10)).replaceAll(' ', '-')}.csv`;
