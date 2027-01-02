// The country sidebar. It follows the "Show" menu: Overview gives the summary card, with the same headings for every
// country. Every other choice gives what is held on that subject, down to the modality or area and stage chosen.
import { companyList } from './companies.js';
import { answer, asOf, conclusion, headline, headlineSources, supported } from './profile.js';
import { OVERVIEW } from './layers.js';
import { chip, openRecords, recordList, terms } from './records.js';
import { day, doubt, esc, moveText, reportLink, stagesOf } from './text.js';
import { someTrials } from './registry.js';
import { tradeCard, tradeDetail } from './trade.js';

const n = (x) => x.toLocaleString('en-GB');
const pc = (x) => (x > 0 && x < 0.1 ? `${(100 * x).toFixed(1)}%` : `${Math.round(100 * x)}%`);
const trials = (k) => `${n(k)} open trial${k === 1 ? '' : 's'}`;

// Which band the country falls in, and the four themes that put it there. No combined figure is shown.
const STEPS = ['Very low', 'Low', 'Moderate', 'High', 'Very high'];
const level = (s) => (Number.isInteger(s) ? STEPS[s] : `${STEPS[Math.floor(s)]} to ${STEPS[Math.ceil(s)].toLowerCase()}`);
function band(atlas, c) {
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

function summary(atlas, c) {
  const headings = atlas.taxonomy.profile_headings;
  const row = ([q, heading]) => {
    const s = c.profile[q];
    return `<div class="fact ${s.status}"><dt>${esc(heading)}</dt><dd>${headline(s)}<span>${esc(s.note)}</span>${supported(s)}<small>Data as of ${esc(asOf(atlas, headlineSources(q, s)))}</small></dd></div>`;
  };
  return `${band(atlas, c)}${conclusion(atlas, c)}<dl class="card">${Object.entries(headings).map(row).join('')}</dl>${tradeCard(atlas, c)}
    <p class="muted">Every country has the same headings. This is an indicative picture from public sources. A gap means this site has no evidence yet.</p>`;
}

// Trials in one modality or area.
function research(atlas, c, layer) {
  const { taxonomy: tax, average } = atlas;
  const [dim, item] = layer.item.split('/');
  const found = c.activity?.[layer.item], all = c.trials?.total ?? 0, group = dim === 'modality' ? 'modality' : 'area';
  const enough = all >= tax.coverage_min_trials;
  const others = Object.entries(c.trials?.[group] ?? {}).filter(([k]) => k !== item).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const items = dim === 'modality' ? tax.modalities : tax.areas;
  return `<p class="headline">${found ? trials(found.trials) : 'No open trials listed'}</p>
    ${found ? `<p>${esc(tax.activity_bands[found.band].label)} research activity.${enough && average?.[group]?.[item] ? ` That is ${pc(found.trials / all)} of the ${n(all)} drug and biologic trials here, against ${pc(average[group][item])} of all trials worldwide.` : ''}</p>` : `<p>No open trial with a site here carries this tag. Tags miss some trials, so this is not proof of absence.</p>`}${found ? someTrials(c, `${group}/${item}`) : ''}
    ${others.length ? `<h3>Largest other ${dim === 'modality' ? 'modalities' : 'areas'} here</h3><ul class="picks">${others.map(([k, v]) => `<li><button class="link" data-pick="${dim}/${esc(k)}">${esc(items[k].label)}</button> <span>${n(v)}</span></li>`).join('')}</ul>` : ''}
    <p class="cite">ClinicalTrials.gov, data as of ${esc(layer.asOf)}. A trial can count under several areas and modalities. Trials show research, not manufacturing or access to treatment.</p>`;
}

// Records on one modality or area, at the stage or for the question chosen.
const SCANS = { openfda_labels: 'US drug labels', dailymed: 'US drug labels', ema_sites: 'EMA product documents', who_pq: 'WHO’s prequalification lists' };
// The automatic scans that would have filled these entries, had they found a maker.
function scanned(atlas, iso3, item, stages) {
  const { sources, not_covered: skip } = atlas.scans ?? { sources: {}, not_covered: {} };
  const ids = new Set(stages.flatMap((a) => sources[`${item}/${a}`] ?? []));
  return [...new Set(Object.keys(SCANS).filter((id) => ids.has(id) && !skip[id]?.includes(iso3)).map((id) => SCANS[id]))];
}

function evidence(atlas, c, layer, iso3) {
  const { taxonomy: tax } = atlas;
  const [dim, item] = layer.item.split('/');
  const made = dim === 'modality';
  const items = made ? tax.modalities : tax.areas, axes = made ? tax.modality_axes : tax.treatment_axes;
  const cell = (a, i = item) => c.cells?.[`${dim}/${i}/${a}`];
  const mine = stagesOf(tax, dim, item);
  const chosen = layer.axis === 'any' ? Object.keys(mine) : [layer.axis];
  const held = chosen.filter((a) => cell(a)), none = chosen.filter((a) => !cell(a)), rest = Object.keys(mine).filter((a) => !chosen.includes(a));
  const names = (list) => new Intl.ListFormat('en-GB').format(list.map((a) => axes[a]));
  const dates = held.flatMap((a) => cell(a).evidence.map((e) => e.record_date)).filter(Boolean).sort();
  const known = Object.keys(items).filter((i) => i !== item && Object.keys(axes).some((a) => cell(a, i)?.evidence.length));
  const active = c.activity?.[layer.item];
  const scans = scanned(atlas, iso3, layer.item, none);
  return `${held.map((a) => `<section><h3>${esc(axes[a])}</h3><p>${chip(tax, cell(a).tier, null, cell(a).shared)}</p><p class="muted">${esc(tax.tiers[cell(a).tier].meaning)}.</p>${recordList(tax, cell(a), `${c.name}, ${items[item].label}, ${axes[a]}`)}</section>`).join('')}
    ${none.length ? `<${held.length ? 'p' : 'p class="headline"'}>${held.length ? `Not assessed: ${esc(names(none))}.` : 'Not assessed yet'}</p>${held.length ? '' : `<p>${scans.length ? `The automatic scan of ${esc(new Intl.ListFormat('en-GB').format(scans))} names no maker here. That is weak evidence, because many makers do not appear in those sources. ` : ''}No search by hand is logged${layer.axis === 'any' ? '' : ` for ${esc(names(none))}`}. This is a gap in this site, not a finding about the country.</p>`}` : ''}
    ${made ? `<h3>Companies named as makers</h3>${companyList(atlas, c, { item, axes: chosen })}` : ''}
    ${rest.some((a) => cell(a)) ? `<h3>${made ? 'Other stages' : 'Other questions'}</h3><ul class="picks">${rest.filter((a) => cell(a)).map((a) => `<li><button class="link" data-axis="${esc(a)}">${esc(axes[a])}</button> ${chip(tax, cell(a).tier, null, cell(a).shared)}</li>`).join('')}</ul>` : ''}
    ${dates.length ? `<p class="cite">Data as of ${esc(day(dates[0]))}${dates[0] === dates.at(-1) ? '' : ` to ${esc(day(dates.at(-1)))}`}, by record.</p>` : `<p class="cite">Atlas records, data as of ${esc(day(atlas.built_at.slice(0, 10)))}.</p>`}
    ${terms(tax, dim)}
    <h3>Alongside</h3>
    <p>${active ? `${trials(active.trials)} here in this ${made ? 'modality' : 'area'}. Trials show research, not ${made ? 'manufacturing' : 'access to treatment'}.` : made && !items[item].tracked ? 'Trials are not tagged for this modality.' : `No open trial listed here in this ${made ? 'modality' : 'area'}.`}<span class="cite">ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}</span></p>${active ? someTrials(c, `${made ? 'modality' : 'area'}/${item}`) : ''}
    ${made && c.decrs ? `<p>${n(c.decrs.sites)} site${c.decrs.sites === 1 ? '' : 's'} registered with FDA to supply the US. Registration names no modality and is not approval.<span class="cite">FDA registration, data as of ${esc(asOf(atlas, ['fda_decrs']))}</span></p>` : ''}
    ${known.length ? `<h3>${made ? 'Other modalities' : 'Other areas'} with records here</h3><ul class="picks side">${known.map((i) => `<li><button class="link" data-pick="${dim}/${esc(i)}">${esc(items[i].label)}</button></li>`).join('')}</ul>` : ''}`;
}

// What the site knows about the country, theme by theme.
function coverage(atlas, c) {
  const themes = { regulator: 'a place on a WHO list', research: `at least ${atlas.taxonomy.coverage_min_trials} open trials, or ${atlas.taxonomy.overview.started_trials} started in the last ten full years`, manufacturing: 'a manufacturing record or US-registered site', treatment: 'a treatment record of its own' };
  const known = c.coverage ?? [];
  return `<p class="headline">${known.length ? `${known.length} of 4 themes have data` : 'No theme has enough data'}</p>
    <ul class="picks">${Object.entries(themes).map(([t, needs]) => `<li>${t[0].toUpperCase()}${t.slice(1)} <span>${known.includes(t) ? 'Has data' : 'Not enough yet'}</span><div class="muted">Needs: ${needs}</div></li>`).join('')}</ul>
    ${c.profile ? `<h3>How sure are we?</h3>${answer(atlas, c, 'certainty')}` : ''}`;
}

function detail(atlas, c, layer, iso3) {
  if (layer.theme === 'manufacturing' || layer.theme === 'treatment') return evidence(atlas, c, layer, iso3);
  if (layer.theme === 'both') return `<p class="headline">${trials(c.activity?.[layer.item]?.trials ?? 0)}</p>${evidence(atlas, c, { ...layer, axis: 'any' }, iso3)}`;
  if (layer.theme === 'trials' && !['all', 'starts', 'elsewhere'].includes(layer.item)) return research(atlas, c, layer);
  if (layer.theme === 'coverage') return coverage(atlas, c);
  if (layer.theme === 'trade') return tradeDetail(atlas, c, layer);
  if (!c.profile) return '<p>The country summary arrives with the next data build.</p>';
  if (layer.theme === 'regulatory') {
    const near = Object.values(atlas.countries).filter((x) => c.region && x.region === c.region);
    return `${answer(atlas, c, 'regulator')}${near.length ? `<h3>In this region</h3><p>${near.filter((x) => x.regulatory.length).length} of ${near.length} countries and territories have a WHO-Listed Authority or a regulator at maturity level 3 or 4.<span class="cite">${esc(c.region)}. WHO lists, data as of ${esc(asOf(atlas, ['who_wla', 'who_ml']))}</span></p>` : ''}`;
  }
  if (layer.item === 'elsewhere') return `<p class="headline">${esc(layer.text(c))}</p><p class="muted">In papers from the last 24 months, registered outside ClinicalTrials.gov.</p><h3>Clinical research</h3>${answer(atlas, c, 'research')}`;
  if (layer.theme === 'trials') return `${answer(atlas, c, 'research')}<h3>What stands out?</h3>${answer(atlas, c, 'focus')}<h3>Which way is research moving?</h3>${answer(atlas, c, 'trend')}`;
  return summary(atlas, c);
}

export function renderPanel(el, atlas, iso3, layer, { onClose, onProfile, onCompare, onItem, onAxis, onTrade, onCountry }) {
  const c = atlas.countries[iso3];
  const stage = layer.axis && layer.axis !== 'any' ? `, ${layer.theme === 'treatment' ? layer.axisLabel.toLowerCase() : layer.axisLabel}` : '';
  const title = { regulatory: 'Regulatory standing', coverage: 'Evidence coverage', trials: ['all', 'starts', 'elsewhere'].includes(layer.item) ? 'Drug and biologic trials' : `Trials: ${layer.itemLabel}`, both: `Tested against made: ${layer.itemLabel}`, manufacturing: `Manufacturing: ${layer.itemLabel}${stage}`, treatment: `Treatment: ${layer.itemLabel}${stage}`, trade: layer.label }[layer.theme];
  el.innerHTML = `<header><h2>${esc(c.name)}</h2><button id="close">Close</button></header>
    <p class="actions"><button id="full">Full profile</button> <button id="versus">Compare</button></p>
    ${title ? `<p class="subject">${esc(title)}</p>` : ''}${detail(atlas, c, layer, iso3)}
    <p class="muted">Something wrong or missing? ${reportLink(title ? `${c.name}, ${title}` : c.name, [], 'Tell us on GitHub')}. Reports are public and need a free account.</p>`;
  el.hidden = false;
  el.scrollTop = 0;
  openRecords(el, atlas, c);
  el.querySelector('#close').onclick = onClose;
  el.querySelector('#full').onclick = onProfile;
  el.querySelector('#versus').onclick = onCompare;
  for (const b of el.querySelectorAll('[data-pick]')) b.onclick = () => onItem(b.dataset.pick);
  for (const b of el.querySelectorAll('[data-axis]')) b.onclick = () => onAxis(b.dataset.axis);
  for (const b of el.querySelectorAll('[data-trade]')) b.onclick = () => onTrade(b.dataset.trade);
  for (const b of el.querySelectorAll('[data-iso]')) b.onclick = () => onCountry(b.dataset.iso);
}
