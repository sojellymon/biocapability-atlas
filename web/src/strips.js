// Where one country sits among the others, one measure at a time. No position is stated and the measures are never combined.
import { asOf } from './profile.js';
import { esc } from './text.js';
import { list, num, the } from './visuals.js';

const pc = (v) => `${Math.round(100 * v)}%`;
const MEASURES = {
  per_million: ['Open trials per million people', (v) => (v < 10 ? v.toFixed(1) : num(Math.round(v)))],
  industry: ['Trials led by industry', pc],
  home: ['Trials with sites in that country only', pc],
  trend: ['Trial starts, last three years against the first three', (v) => (Math.abs(v - 1) < 0.005 ? 'no change' : `${v >= 1 ? '+' : '−'}${Math.abs(Math.round(100 * (v - 1)))}%`)],
  mab: ['Trials of mAbs and recombinant proteins', pc],
};

// Where a value falls along the strip, as a percentage. Rates per person use a stretched scale.
function along(k, values) {
  const scale = (v) => (k === 'per_million' ? Math.log10(v) : v), ends = values.map(scale), lo = Math.min(...ends), hi = Math.max(...ends);
  return (v) => 1 + (98 * (scale(v) - lo)) / (hi - lo || 1);
}

// The same marks for two or three countries at once, each named under its own mark. Used at the top of a comparison.
export function marked(atlas, picked) {
  const all = atlas.spread ?? {}, name = (k) => atlas.countries[k].name;
  const strip = (k) => {
    const [label, say] = MEASURES[k], held = Object.entries(all).filter(([, x]) => x[k] != null), mine = picked.filter((i) => all[i]?.[k] != null);
    if (!mine.length) return '';
    const x = along(k, held.map(([, v]) => v[k]));
    // Names all go to the emptier side, shortest stem nearest that side, so no stem crosses a name.
    const spot = (i) => x(all[i][k]), high = mine.reduce((a, i) => a + spot(i), 0) / mine.length > 50, before = (p) => (high ? p > 35 : p > 70);
    const at = [...mine].sort((a, b) => (high ? 1 : -1) * (spot(a) - spot(b)));
    const missing = picked.filter((i) => !mine.includes(i));
    return `<div class="many"><h4>${label}</h4><div class="track" style="--rows:${at.length}">${held.map(([i, v]) => `<i style="left:${x(v[k]).toFixed(2)}%" data-t="${esc(`${name(i)}: ${say(v[k])}`)}"></i>`).join('')}
      ${at.map((i, row) => { const p = spot(i); return `<u style="left:${p.toFixed(2)}%;--row:${row}"></u><span style="${before(p) ? `right:${(100 - p).toFixed(2)}%` : `left:${p.toFixed(2)}%`};--row:${row}">${esc(name(i))} <b>${say(all[i][k])}</b></span>`; }).join('')}</div>
      ${missing.length ? `<p class="muted">Not enough data for ${esc(list(missing.map((i) => the(name(i)))))}.</p>` : ''}</div>`;
  };
  const drawn = ['per_million', 'industry', 'home', 'trend'].map(strip).join('');
  return !drawn ? '' : `<div class="lanes">${drawn}</div><p class="muted">One green mark for each country with at least ${atlas.taxonomy.coverage_min_trials} open trials. Left is low and right is high, which is neither good nor bad. Trials per million uses a stretched scale. Each measure stands alone.</p>
    <p class="cite">Trials: ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}. Population: World Bank, data as of ${esc(asOf(atlas, ['wb_population']))}.</p>`;
}

export function strips(atlas, iso3) {
  const all = atlas.spread, c = atlas.countries[iso3];
  if (!all?.[iso3]) return '';
  const usual = atlas.typical?.[''] ?? {}, middle = { ...Object.fromEntries(Object.entries(usual).map(([k, x]) => [k, x.value])), mab: usual.shares?.['modality/mab_mamm'] };
  const strip = ([k, [label, say]]) => {
    const held = Object.entries(all).filter(([, x]) => x[k] != null), mine = all[iso3][k];
    const spot = along(k, held.map(([, x]) => x[k])), x = (v) => `${spot(v).toFixed(2)}%`;
    const line = (v, a, b, colour, w, t) => `<line x1="${x(v)}" x2="${x(v)}" y1="${a}" y2="${b}" stroke="${colour}" stroke-width="${w}" ${t ? `data-t="${esc(t)}"` : ''}/>`;
    return `<div class="strip"><h4>${label}</h4><p>${mine == null ? `<span class="muted">Not enough data for ${esc(the(c.name))}</span>` : `<b>${esc(c.name)} ${say(mine)}</b>`}${middle[k] == null ? '' : ` <span class="muted">Typical country ${say(middle[k])}</span>`}</p>
      <svg width="100%" height="36" aria-hidden="true">${held.map(([i, v]) => line(v[k], 7, 29, '#3d813a', 2.5, `${atlas.countries[i].name}: ${say(v[k])}`).replace('<line', '<line opacity=".45"')).join('')}${middle[k] == null ? '' : line(middle[k], 2, 34, '#1c1a18', 2, `Typical country: ${say(middle[k])}`)}${mine == null ? '' : line(mine, 0, 36, '#b00518', 5, `${c.name}: ${say(mine)}`)}</svg></div>`;
  };
  return `<section><h3>Beside other countries</h3><p class="muted">One mark for each of the ${Object.keys(all).length} countries with at least ${atlas.taxonomy.coverage_min_trials} open trials. Red is ${esc(the(c.name))} and black is the typical country, the middle one. Left is low and right is high, which is neither good nor bad. Each measure stands alone, and none is a score.</p>
    ${Object.entries(MEASURES).map(strip).join('')}
    <p class="muted">Trials per million uses a stretched scale, so that low rates can be told apart. Countries without a figure are left out of that measure.</p>
    <p class="cite">Trials: ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}. Population: World Bank, data as of ${esc(asOf(atlas, ['wb_population']))}.</p></section>`;
}
