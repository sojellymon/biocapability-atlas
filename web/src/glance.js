// A country at a glance: the first screen of its profile. Band, what is tested and made, how trials are moving, and trade.
// Every figure here is given again, with its source, further down the page.
import { flatMap } from './flat.js';
import { grades } from './grid.js';
import { BANDS, OVERVIEW } from './layers.js';
import { asOf } from './profile.js';
import { doubt, esc, moveText, stagesOf } from './text.js';
import { flow, money, place, WAYS } from './trade.js';
import { list, the } from './visuals.js';

const n = (x) => x.toLocaleString('en-GB');
const trials = (k) => `${n(k)} open trial${k === 1 ? '' : 's'}`;

// Which band the country falls in, and the four themes that put it there. No combined figure is shown.
const STEPS = ['Very low', 'Low', 'Moderate', 'High', 'Very high'];
const level = (s) => (Number.isInteger(s) ? STEPS[s] : `${STEPS[Math.floor(s)]} to ${STEPS[Math.ceil(s)].toLowerCase()}`);
export function band(atlas, c) {
  const rules = atlas.taxonomy.overview, o = c.overview;
  if (!rules || !o) return '';
  const count = (k, one) => `${n(k)} ${one}${k === 1 ? '' : 's'}`;
  const why = {
    research: (t) => `${trials(t.trials)}${t.started ? ` (${n(t.started)} started in the last ten full years)` : ''}${t.eu_only ? ` and ${n(t.eu_only)} only on the EU’s register` : ''}, ${count(t.articles, 'article')} on the modalities tracked`,
    manufacturing: (t) => `records for ${count(t.modalities, 'modality').replace('modalitys', 'modalities')}, ${count(t.sites, 'US-registered site')}`,
    regulator: () => 'on a WHO list',
    health: (t) => `WHO index ${t.value} of 100 (${t.year})`,
  };
  // Only where the rate per person raised the step.
  const rate = (k) => { const x = k / c.population.value * 1e6; return x < 10 ? x.toFixed(1) : n(Math.round(x)); };
  const raised = {
    research: (t) => `${rate(t.trials)} trials and ${rate(t.articles)} articles`,
    manufacturing: (t) => `${rate(t.sites)} sites`,
  };
  const credit = (t, x) => (x.raised && c.population ? `. Raised for size: ${raised[t](x)} per million people` : '');
  const without = o.without_searches;
  const reasons = [
    ...(o.band == null || !o.themes.research?.started ? [] : [`Only ${trials(o.themes.research.trials)} here, so it qualifies on the ${n(o.themes.research.started)} trials started in the last ten full years.`]),
    ...(o.near === undefined ? [] : [`It sits close to the line with ${esc(rules.bands[o.near])}, so a small change in the rules would move it.`]),
    ...(without === undefined ? [] : [`It relies on records found by extra searching, which some countries have had more of. Without them ${without === null ? 'there would not be enough evidence for a band' : `it would be ${esc(rules.bands[without])}`}.`]),
  ];
  const doubts = reasons.length ? `<p class="muted"><strong>Why ${o.provisional ? 'provisional' : 'borderline'}?</strong> ${reasons.join(' ')}</p>` : '';
  const moved = o.moved ? `<p class="muted">${esc(moveText(rules.bands, o.moved))}</p>` : '';
  const lines = Object.entries(rules.labels).map(([t, label]) => `<div><dt>${esc(label)}</dt><dd>${o.themes[t] ? `<strong>${level(o.themes[t].step)}</strong>: ${why[t](o.themes[t])}${credit(t, o.themes[t])}` : `<span class="muted">${t === 'regulator' ? (c.transitional ? 'On WHO’s transitional list only, so left out' : 'Not on a WHO list, so left out') : 'Not enough evidence'}</span>`}</dd></div>`).join('');
  // The card shows the four levels in one line. The counts behind them fold away, because the headings below give most of them again.
  const left = { regulator: 'left out' };
  const steps = Object.entries(rules.labels).map(([t, label]) => `<span>${esc(label)} <strong>${o.themes[t] ? level(o.themes[t].step).toLowerCase() : left[t] ?? 'not enough evidence'}</strong></span>`).join(' ');
  return `<section class="band"><p class="headline${o.band == null ? ' quiet' : ''}">${esc(rules.bands[o.band] ?? 'Not enough evidence')}${doubt(o)}</p>
    <p class="muted">${o.band == null ? `${esc(o.why)} This is a gap in the evidence, not a finding of weakness.` : `One of five broad bands, from ${esc(rules.bands[4])} to ${esc(rules.bands[0])}. What put it there:`}</p>
    <p class="steps">${steps}</p>${doubts}${moved}<details><summary>The evidence behind each level</summary><dl>${lines}</dl></details>
    <p class="cite">Data as of ${esc(asOf(atlas, OVERVIEW))}. The Methods page gives the rules.</p></section>`;
}

// Every modality: open trials beside the best grade for drug substance and for drug product. Sixteen rows for every country, so two pages compare.
export const WORDS = { T1: 'Official', T2: 'Likely', T3: 'Signal', T0: 'None found' };
export const held = (g) => Boolean(g) && g[1] !== 'T0';
const low = (s) => (/^(mAbs|mRNA)/.test(s) ? s : s[0].toLowerCase() + s.slice(1));
function tested(atlas, c) {
  const tax = atlas.taxonomy, least = tax.profile_rules?.standout_trials ?? 10;
  const all = Object.entries(tax.modalities).map(([m, { label, tracked }]) => {
    const axes = Object.keys(stagesOf(tax, 'modality', m)), g = grades(c, m);
    return { label, tracked, trials: c.activity?.[`modality/${m}`]?.trials ?? 0, ds: g.ds, dp: g.dp, has: (s) => axes.some((a) => a.endsWith(s)) };
  });
  if (!all.some((r) => r.trials || r.ds || r.dp)) return '<p>No trial in a tracked modality and no manufacturing record held. That is a gap in this site, not a finding about the country.</p>';
  const stops = all.filter((r) => r.trials >= least && !held(r.ds) && !held(r.dp)).map((r) => low(r.label));
  const grade = (r, s) => `<td>${!r.has(s) ? '<span class="off">Does not apply</span>' : r[s] ? `<span class="${r[s][1]}">${WORDS[r[s][1]]}</span>` : '<span class="off">Not assessed</span>'}</td>`;
  return `<table class="tested"><thead><tr><th scope="col">Modality</th><th scope="col" class="n">Open trials</th><th scope="col">Drug substance</th><th scope="col">Drug product</th></tr></thead><tbody>${all.map((r) => `<tr><th scope="row">${esc(r.label)}</th><td class="n">${r.tracked ? n(r.trials) : '<span class="off">Not counted</span>'}</td>${grade(r, 'ds')}${grade(r, 'dp')}</tr>`).join('')}</tbody></table>
    <p class="muted">${stops.length ? `At least ${least} open trials here but no manufacturing record held for ${esc(list(stops))}: a gap in this site, not a finding about ${esc(the(c.name))}. ` : ''}Each grade is the best held, clinical or commercial. Trials never count as evidence of making.</p>`;
}

function moving(atlas, c) {
  const years = atlas.trend_years, started = c.trends?.started, home = c.trends?.home;
  if (!years?.length || !started?.some(Boolean)) return '<p>No trial started here in the last ten full years.</p>';
  const sum = (a) => a.reduce((x, y) => x + y, 0), top = Math.max(...started);
  const said = (y, i) => `${y}: ${n(started[i])} started${home ? `, ${n(home[i])} with sites only here` : ''}`;
  return `<p>${n(sum(started.slice(-3)))} started from ${years.at(-3)} to ${years.at(-1)}, against ${n(sum(started.slice(0, 3)))} from ${years[0]} to ${years[2]}.</p>
    <div class="columns" role="img" aria-label="${esc(`Trials started each year. ${years.map(said).join('. ')}`)}">${years.map((y, i) => `<i data-t="${esc(said(y, i))}" style="--h:${(100 * started[i]) / top}%;--home:${home ? (100 * home[i]) / (started[i] || 1) : 100}%"></i>`).join('')}</div>
    <p class="muted ends"><span>${years[0]}</span>${home ? '<span>Dark: sites only here. Light: shared.</span>' : ''}<span>${years.at(-1)}</span></p>`;
}

function traded(atlas, c) {
  if (!atlas.trade || !c.trade) return '';
  const side = (way) => { const f = flow(atlas, c, 'all', way); return `<div><b>${WAYS[way]} ${f ? money(f.value) : 'none recorded'}</b>${f ? f.partners.slice(0, 3).map((p) => `<span>${esc(place(atlas, p.iso3))} ${Math.round((100 * p.value) / f.value)}%</span>`).join('') : ''}</div>`; };
  return `<div class="sides">${Object.keys(WAYS).map(side).join('')}</div><p class="muted">Largest partners by value, ${esc(atlas.trade.years.at(-1))}. Trade does not show where goods were made.</p>`;
}

export function glance(atlas, iso3) {
  const c = atlas.countries[iso3], p = c.profile, records = Object.values(c.cells ?? {}).flatMap((x) => x.sources ?? (x.evidence ?? []).map((e) => e.source_id));
  const head = (q) => `<h3>${esc(p?.[q]?.headline ?? '')}</h3>`;
  return `<section class="glance"><div class="top"><div><h2>${esc(c.name)}</h2>${band(atlas, c)}</div><canvas role="img" aria-label="World map of the Overview bands, with ${esc(the(c.name))} outlined in red"></canvas></div>
    <div class="parts2"><div>${head('manufacturing')}${tested(atlas, c)}</div><div>${head('research')}${moving(atlas, c)}${traded(atlas, c)}
      ${p?.certainty ? `<p class="sure"><b>${esc(p.certainty.headline)}.</b> ${esc(p.certainty.note ?? '')}</p>` : ''}</div></div>
    <p class="cite">Trials: ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}. ${records.length ? `Manufacturing records: data as of ${esc(asOf(atlas, records))}. ` : ''}${atlas.trade && c.trade ? `Trade: ${esc(atlas.sources.baci.name)}, data as of ${esc(atlas.sources.baci.data_as_of)}. ` : ''}The sections below give each source.</p></section>`;
}

export function drawGlance(el, atlas, shapes, iso3, onCountry) {
  const names = atlas.taxonomy.overview?.bands, o = (k) => atlas.countries[k]?.overview;
  if (!names) return;
  flatMap(el.querySelector('.glance canvas'), shapes, {
    mark: iso3, fill: (k) => BANDS[o(k)?.band], over: (k) => (o(k)?.provisional ? 'stripes' : null),
    say: (k) => (names[o(k)?.band] ? `${names[o(k).band]}${doubt(o(k))}` : 'Not enough evidence'), onPick: (k) => atlas.countries[k] && k !== iso3 && onCountry(k),
  });
}
