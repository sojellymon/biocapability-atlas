// Where one country sits among the others, one measure at a time. No position is stated and the measures are never combined.
import { asOf } from './profile.js';
import { esc } from './text.js';
import { num, the } from './visuals.js';

const pc = (v) => `${Math.round(100 * v)}%`;
const MEASURES = {
  per_million: ['Open trials per million people', (v) => (v < 10 ? v.toFixed(1) : num(Math.round(v)))],
  industry: ['Trials led by industry', pc],
  home: ['Trials with sites in that country only', pc],
  trend: ['Trial starts, last three years against the first three', (v) => (Math.abs(v - 1) < 0.005 ? 'no change' : `${v >= 1 ? '+' : '−'}${Math.abs(Math.round(100 * (v - 1)))}%`)],
  mab: ['Trials of mAbs and recombinant proteins', pc],
};

export function strips(atlas, iso3) {
  const all = atlas.spread, c = atlas.countries[iso3];
  if (!all?.[iso3]) return '';
  const usual = atlas.typical?.[''] ?? {}, middle = { ...Object.fromEntries(Object.entries(usual).map(([k, x]) => [k, x.value])), mab: usual.shares?.['modality/mab_mamm'] };
  const strip = ([k, [label, say]]) => {
    const held = Object.entries(all).filter(([, x]) => x[k] != null), mine = all[iso3][k], wide = k === 'per_million';
    const scale = (v) => (wide ? Math.log10(v) : v);
    const ends = held.map(([, x]) => scale(x[k])), lo = Math.min(...ends), hi = Math.max(...ends);
    const x = (v) => `${(1 + (98 * (scale(v) - lo)) / (hi - lo || 1)).toFixed(2)}%`;
    const line = (v, a, b, colour, w, t) => `<line x1="${x(v)}" x2="${x(v)}" y1="${a}" y2="${b}" stroke="${colour}" stroke-width="${w}" ${t ? `data-t="${esc(t)}"` : ''}/>`;
    return `<div class="strip"><h4>${label}</h4><p>${mine == null ? `<span class="muted">Not enough data for ${esc(the(c.name))}</span>` : `<b>${esc(c.name)} ${say(mine)}</b>`}${middle[k] == null ? '' : ` <span class="muted">Typical country ${say(middle[k])}</span>`}</p>
      <svg width="100%" height="36" aria-hidden="true">${held.map(([i, v]) => line(v[k], 7, 29, '#3d813a', 2.5, `${atlas.countries[i].name}: ${say(v[k])}`).replace('<line', '<line opacity=".45"')).join('')}${middle[k] == null ? '' : line(middle[k], 2, 34, '#1c1a18', 2, `Typical country: ${say(middle[k])}`)}${mine == null ? '' : line(mine, 0, 36, '#b00518', 5, `${c.name}: ${say(mine)}`)}</svg></div>`;
  };
  return `<section><h3>Beside other countries</h3><p class="muted">One mark for each of the ${Object.keys(all).length} countries with at least ${atlas.taxonomy.coverage_min_trials} open trials. Red is ${esc(the(c.name))} and black is the typical country, the middle one. Left is low and right is high, which is neither good nor bad. Each measure stands alone, and none is a score.</p>
    ${Object.entries(MEASURES).map(strip).join('')}
    <p class="muted">Trials per million uses a stretched scale, so that low rates can be told apart. Countries without a figure are left out of that measure.</p>
    <p class="cite">Trials: ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}. Population: World Bank, data as of ${esc(asOf(atlas, ['wb_population']))}.</p></section>`;
}
