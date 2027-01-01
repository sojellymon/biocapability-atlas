// From trial to product: for each modality, open trials beside the best grade for drug substance and for drug product.
import { grades } from './grid.js';
import { asOf } from './profile.js';
import { esc, stagesOf } from './text.js';
import { list, num, the } from './visuals.js';

const WORDS = { T1: 'Official', T2: 'Likely', T3: 'Signal', T0: 'Searched, none found' };
const held = (g) => Boolean(g) && g[1] !== 'T0';
const low = (s) => (/^(mAbs|mRNA)/.test(s) ? s : s[0].toLowerCase() + s.slice(1));

function row(tax, c, item) {
  const g = grades(c, item), axes = Object.keys(stagesOf(tax, 'modality', item));
  return { item, label: tax.modalities[item].label, tracked: tax.modalities[item].tracked, trials: c.activity?.[`modality/${item}`]?.trials ?? 0, ds: g.ds, dp: g.dp, applies: { ds: axes.some((a) => a.endsWith('ds')), dp: axes.some((a) => a.endsWith('dp')) } };
}
const tests = (r) => (r.trials ? num(r.trials) : r.tracked ? 'None listed' : 'Not counted');
const grade = (r, s) => (!r.applies[s] ? 'Does not apply' : r[s] ? WORDS[r[s][1]] : 'Not assessed');
const rows = (atlas, c) => Object.keys(atlas.taxonomy.modalities).map((m) => row(atlas.taxonomy, c, m)).filter((r) => r.trials || r.ds || r.dp);

export function chainSection(atlas, c) {
  const all = rows(atlas, c), least = atlas.taxonomy.profile_rules?.standout_trials ?? 10;
  if (!all.length) return '';
  const stops = all.filter((r) => r.trials >= least && !held(r.ds) && !held(r.dp)).map((r) => low(r.label));
  const tested = all.some((r) => r.trials >= least);
  const ids = [...new Set(Object.entries(c.cells ?? {}).filter(([k]) => k.startsWith('modality/')).flatMap(([, x]) => x.sources ?? (x.evidence ?? []).map((e) => e.source_id)))];
  // Circles grow with the number of trials, by area. The figure is always beside them.
  const size = (n) => Math.round(Math.min(34, 6 + Math.sqrt(n)));
  const stop = (text, cls, join, style = '') => `<td class="${join ? 'join' : ''}"><div><i class="${cls}" ${style}></i><span>${text}</span></div></td>`;
  const step = (r, s, join) => stop(grade(r, s), r[s]?.[1] ?? 'none', join);
  return `<section><h3>From trial to product</h3>
    <p>${stops.length ? `At least ${least} open trials here, but no manufacturing record held, for ${esc(list(stops))}. That is a gap in this site, not a finding about ${esc(the(c.name))}.` : tested ? `Every modality with at least ${least} open trials here also has a manufacturing record.` : `No modality has ${least} open trials here.`}</p>
    <table class="chain"><thead><tr><th scope="col">Modality</th><th scope="col">Open trials</th><th scope="col">Drug substance</th><th scope="col">Drug product</th></tr></thead><tbody>${all.map((r) => `<tr><th scope="row">${esc(r.label)}</th>${stop(tests(r), r.trials ? 'trials' : 'none', false, r.trials ? `style="--d:${size(r.trials)}px"` : '')}${step(r, 'ds', r.trials > 0 && held(r.ds))}${step(r, 'dp', held(r.ds) && held(r.dp))}</tr>`).join('')}</tbody></table>
    <p class="muted">A bigger circle means more trials. Each grade is the best held, clinical or commercial. A line joins neighbouring stages that both have evidence; it does not mean the same product moves between them. Trials never count as evidence of making.</p>
    <p class="cite">Trials: ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}. Manufacturing records: data as of ${esc(asOf(atlas, ids))}.</p></section>`;
}

// The same three stages as rows for the comparison of countries.
export function chainRows(atlas, all) {
  const { taxonomy: tax } = atlas;
  const dot = (cls) => `<i class="${cls}"></i>`;
  return Object.keys(tax.modalities).filter((m) => all.some((c) => { const r = row(tax, c, m); return r.trials || r.ds || r.dp; })).map((m) => [esc(tax.modalities[m].label), ...all.map((c) => {
    const r = row(tax, c, m);
    return `<div class="stops"><span>${dot(r.trials ? 'trials' : 'none')}Trials: ${tests(r).toLowerCase()}</span>${['ds', 'dp'].filter((s) => r.applies[s]).map((s) => `<span>${dot(r[s]?.[1] ?? 'none')}${s.toUpperCase()}: ${grade(r, s).toLowerCase()}</span>`).join('')}</div>`;
  })]);
}
