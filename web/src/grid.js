// Every country against every modality on one page. The same grades as the globe and table, in words, A to Z.
import { asOf } from './profile.js';
import { esc } from './text.js';

const ORDER = ['T1', 'T2', 'T3', 'T0'];
const SHORT = { T1: 'Official', T2: 'Likely', T3: 'Signal', T0: 'None found' };
const STAGE = { ds: 'DS', dp: 'DP' };

// The best grade for drug substance and for drug product, clinical or commercial.
export function grades(c, item) {
  return Object.fromEntries(Object.keys(STAGE).map((s) => {
    const held = ['clinical', 'commercial'].map((k) => [k, c.cells?.[`modality/${item}/${k}_${s}`]?.tier]).filter(([, t]) => ORDER.includes(t)).sort((a, b) => ORDER.indexOf(a[1]) - ORDER.indexOf(b[1]));
    return [s, held[0]];
  }).filter(([, x]) => x));
}

export function renderGrid(el, atlas, { region, regions }, { onBack, onTable, onRegion, onCell, onCountry, onModality }) {
  const { taxonomy: tax } = atlas, items = Object.entries(tax.modalities);
  const all = Object.entries(atlas.countries).filter(([, c]) => !region || c.region === region).sort((a, b) => a[1].name.localeCompare(b[1].name));
  const rows = all.map(([k, c]) => [k, c, items.map(([m]) => grades(c, m))]).filter(([, , g]) => g.some((x) => Object.keys(x).length));
  const ids = [...new Set(rows.flatMap(([, c]) => Object.entries(c.cells ?? {}).filter(([k]) => k.startsWith('modality/')).flatMap(([, x]) => x.sources ?? [])))];
  const words = (g) => Object.entries(g).map(([s, [k, t]]) => `${s === 'ds' ? 'drug substance' : 'drug product'}: ${tax.tiers[t].label.toLowerCase()} (${k})`).join('; ');
  const cell = ([k, c], m, label, g) => (Object.keys(g).length
    ? `<td><button data-cell="${k}/${m}" aria-label="${esc(`${c.name}, ${label}. ${words(g)}`)}" title="${esc(words(g))}">${Object.entries(g).map(([s, [, t]]) => `<span class="${t}">${STAGE[s]} ${SHORT[t]}</span>`).join('')}</button></td>` : '<td></td>');
  el.innerHTML = `<div class="full"><button id="back">Back</button><div class="tabs" role="group" aria-label="Table view"><button data-headlines aria-pressed="false">Headlines</button><button aria-pressed="true">Manufacturing grid</button></div><h2>Manufacturing grid</h2>
    <p>Manufacturing evidence for every country and modality. DS is drug substance and DP is drug product. Each shows its best grade, clinical or commercial. Select a cell to read the records.</p>
    <p class="muted">${['T1', 'T2', 'T3', 'T0'].map((t) => `<strong>${SHORT[t]}</strong>: ${tax.tiers[t].meaning.replace(/^./, (x) => x.toLowerCase())}`).join('. ')}. A blank means not assessed: no record here, and no search logged. A fuller row can mean more searching, not more capability.</p>
    <p><label>Region <select id="gridregion"><option value="">All</option>${regions.map((r) => `<option ${r === region ? 'selected' : ''}>${esc(r)}</option>`).join('')}</select></label>
    <span class="muted">${rows.length} of ${all.length} countries and territories, A to Z. The rest have no manufacturing record or search.</span></p>
    <div class="scroll gridbox" tabindex="0" role="region" aria-label="Manufacturing grid"><table class="grid"><thead><tr><th scope="col">Country</th>${items.map(([m, v]) => `<th scope="col"><button data-modality="${m}">${esc(v.label)}</button></th>`).join('')}</tr></thead>
    <tbody>${rows.map(([k, c, g]) => `<tr><th scope="row"><button class="link" data-iso="${k}">${esc(c.name)}</button></th>${items.map(([m, v], i) => cell([k, c], m, v.label, g[i])).join('')}</tr>`).join('')}</tbody></table></div>
    <p class="cite">Manufacturing records: data as of ${esc(asOf(atlas, ids))}. Trials, US registration and trade are not counted here.</p></div>`;
  el.querySelector('#back').onclick = onBack;
  el.querySelector('[data-headlines]').onclick = onTable;
  el.querySelector('#gridregion').onchange = (e) => onRegion(e.target.value);
  el.querySelector('.grid').onclick = (e) => {
    const b = e.target.closest('button');
    if (b?.dataset.cell) onCell(...b.dataset.cell.split('/'));
    else if (b?.dataset.iso) onCountry(b.dataset.iso);
    else if (b?.dataset.modality) onModality(b.dataset.modality);
  };
}
