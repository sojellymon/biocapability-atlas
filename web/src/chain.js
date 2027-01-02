// From trial to product, for the comparison of countries: open trials beside the best grade for drug substance and for drug product.
import { grades } from './grid.js';
import { esc, stagesOf } from './text.js';
import { num } from './visuals.js';

const WORDS = { T1: 'Official', T2: 'Likely', T3: 'Signal', T0: 'Searched, none found' };

function row(tax, c, item) {
  const g = grades(c, item), axes = Object.keys(stagesOf(tax, 'modality', item));
  return { item, label: tax.modalities[item].label, tracked: tax.modalities[item].tracked, trials: c.activity?.[`modality/${item}`]?.trials ?? 0, ds: g.ds, dp: g.dp, applies: { ds: axes.some((a) => a.endsWith('ds')), dp: axes.some((a) => a.endsWith('dp')) } };
}
const tests = (r) => (r.trials ? num(r.trials) : r.tracked ? 'None listed' : 'Not counted');
const grade = (r, s) => (!r.applies[s] ? 'Does not apply' : r[s] ? WORDS[r[s][1]] : 'Not assessed');
export function chainRows(atlas, all) {
  const { taxonomy: tax } = atlas;
  const dot = (cls) => `<i class="${cls}"></i>`;
  return Object.keys(tax.modalities).filter((m) => all.some((c) => { const r = row(tax, c, m); return r.trials || r.ds || r.dp; })).map((m) => [esc(tax.modalities[m].label), ...all.map((c) => {
    const r = row(tax, c, m);
    return `<div class="stops"><span>${dot(r.trials ? 'trials' : 'none')}Trials: ${tests(r).toLowerCase()}</span>${['ds', 'dp'].filter((s) => r.applies[s]).map((s) => `<span>${dot(r[s]?.[1] ?? 'none')}${s.toUpperCase()}: ${grade(r, s).toLowerCase()}</span>`).join('')}</div>`;
  })]);
}
