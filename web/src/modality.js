// One modality at a time: which countries research it, which have manufacturing evidence, and where evidence is missing.
import { asOf } from './profile.js';
import { esc } from './text.js';

const ORDER = ['T1', 'T2', 'T3'];

export function renderModality(el, atlas, item, { onPick, onCountry, onBack }) {
  const { taxonomy: tax } = atlas;
  const items = tax.modalities, axes = tax.modality_axes;
  const least = tax.profile_rules?.standout_trials ?? 10;
  const label = items[item].label;
  const rows = Object.entries(atlas.countries).map(([iso3, c]) => {
    const cells = Object.keys(axes).map((a) => [a, c.cells?.[`modality/${item}/${a}`]]).filter(([, x]) => x);
    return {
      iso3, name: c.name, trials: c.activity?.[`modality/${item}`]?.trials ?? 0, ids: cells.flatMap(([, x]) => x.evidence.map((e) => e.source_id)),
      made: cells.filter(([, x]) => x.evidence.length).sort((a, b) => ORDER.indexOf(a[1].tier) - ORDER.indexOf(b[1].tier)),
      empty: cells.filter(([, x]) => !x.evidence.length),
    };
  }).sort((a, b) => a.name.localeCompare(b.name)); // by name, so the list never reads as a ranking
  const active = (r) => r.trials >= least;
  const both = rows.filter((r) => active(r) && r.made.length);
  const missing = rows.filter((r) => active(r) && !r.made.length);
  const made = rows.filter((r) => !active(r) && r.made.length);
  const few = rows.filter((r) => r.trials && !active(r) && !r.made.length).length;
  const tracked = items[item].tracked;

  const evidence = (r) => [...r.made, ...r.empty].map(([a, x]) => `<div>${esc(axes[a])}: ${esc(tax.tiers[x.tier].label)}</div>`).join('') || '<span class="muted">Not assessed</span>';
  const table = (list) => `<div class="scroll"><table><thead><tr><th scope="col">Country</th>${tracked ? '<th scope="col" class="n">Open trials</th>' : ''}<th scope="col">Manufacturing evidence</th></tr></thead><tbody>${list.map((r) => `<tr><th scope="row"><button class="link" data-iso="${r.iso3}">${esc(r.name)}</button></th>${tracked ? `<td class="n">${r.trials.toLocaleString('en-GB')}</td>` : ''}<td>${evidence(r)}</td></tr>`).join('')}</tbody></table></div>`;
  const group = (title, text, list) => `<h3>${title}: ${list.length}</h3><p class="muted">${text}</p>${list.length ? table(list) : ''}`;
  const sources = [...new Set(rows.flatMap((r) => r.ids))];

  el.innerHTML = `<div><button id="back">Back</button><h2>${esc(label)}</h2>
    <p><label>Modality <select id="pick">${Object.entries(items).map(([k, v]) => `<option value="${esc(k)}" ${k === item ? 'selected' : ''}>${esc(v.label)}</option>`).join('')}</select></label></p>
    <p class="muted">Trials show where products are tested, never where they are made. This page sets the two side by side to show where manufacturing evidence is missing. Countries are listed by name.</p>
    ${tracked ? `${group('Research and manufacturing evidence', `At least ${least} open trials, and at least one manufacturing record.`, both)}
    ${group('Research, but no manufacturing evidence yet', `At least ${least} open trials and no manufacturing record. This is a gap in this site’s evidence, not a finding about the country.`, missing)}
    ${group('Manufacturing evidence, with little or no research', `A manufacturing record and fewer than ${least} open trials.`, made)}
    ${few ? `<p class="muted">Another ${few} ${few === 1 ? 'country has' : 'countries have'} fewer than ${least} open trials and no manufacturing record.</p>` : ''}`
    : `<p>Trials are not tagged for this modality, so only manufacturing evidence is shown.</p>${group('Manufacturing evidence', 'At least one manufacturing record.', made)}`}
    <p class="cite">${tracked ? `Trials: ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}. Tags are keyword matches and miss some trials. ` : ''}${sources.length ? `Manufacturing records: data as of ${esc(asOf(atlas, sources))}. Open a country to read them.` : 'No manufacturing record for this modality yet.'}</p></div>`;
  el.querySelector('#back').onclick = onBack;
  el.querySelector('#pick').onchange = (e) => onPick(e.target.value);
  for (const b of el.querySelectorAll('[data-iso]')) b.onclick = () => onCountry(b.dataset.iso);
}
