// Two or three countries side by side: the same rows for each, in the order chosen. No score, no winner, no ranking.
import { chainRows } from './chain.js';
import { differs } from './differs.js';
import { asOf, headline, headlineSources, supported } from './profile.js';
import { attach } from './search.js';
import { day, esc } from './text.js';
import { tradeRows } from './trade.js';

export const MOST = 3;
const ORDER = ['T1', 'T2', 'T3', 'T0'];
const n = (x) => x.toLocaleString('en-GB');
const pc = (x) => (x > 0 && x < 0.1 ? `${(100 * x).toFixed(1)}%` : `${Math.round(100 * x)}%`);

export function renderCompare(el, atlas, picked, { search, onChange, onBack }) {
  const { taxonomy: tax, average, sources } = atlas;
  const usual = (k) => atlas.typical?.['']?.[k]?.value; // the middle country worldwide
  const all = picked.map((k) => atlas.countries[k]);
  const alike = (c) => atlas.typical?.[c.income?.group]?.per_million?.value; // the middle country of similar income
  const date = (id) => esc(day(sources[id]?.data_as_of) || 'not loaded');
  const enough = (c) => (c.trials?.total ?? 0) >= tax.coverage_min_trials;
  const muted = (t) => `<span class="muted">${t}</span>`;
  // A table with one row per item and one column per country.
  const table = (what, rows, extra) => `<div class="scroll"><table class="compare"><thead><tr><th scope="col">${what}</th>${all.map((c) => `<th scope="col">${esc(c.name)}</th>`).join('')}${extra ? `<th scope="col">${extra}</th>` : ''}</tr></thead><tbody>${rows.map(([label, ...cells]) => `<tr><th scope="row">${label}</th>${cells.map((x, i) => `<td data-c="${esc(all[i]?.name ?? extra ?? '')}"><div>${x}</div></td>`).join('')}</tr>`).join('')}</tbody></table></div>`;

  // Shares need enough trials; the average has a value on every such row.
  const share = (label, get, usual) => [label, ...all.map((c) => (enough(c) ? pc(get(c.trials)) : muted('Too few trials'))), usual == null ? '' : pc(usual)];
  const early = (p) => (p.PHASE1 ?? 0) + (p.EARLY_PHASE1 ?? 0);
  const years = atlas.trend_years;
  const counts = { all: (t) => t.started, only: (t) => t.home, shared: (t) => t.started.map((x, i) => x - t.home[i]) };
  const sum3 = (c, from, part = 'all') => counts[part](c.trends).slice(from, from + 3 || undefined).reduce((a, b) => a + b, 0);
  const yearly = (c, from) => Math.round(sum3(c, from) / 3);
  const signed = (r) => Math.abs(r - 1) < 0.005 ? 'No change' : `${r >= 1 ? '+' : '−'}${Math.abs(Math.round(100 * (r - 1)))}%`;
  const million = (x) => x.toLocaleString('en-GB', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const trials = !average ? '' : table('Trials', [
    ...(all.some((c) => c.income) ? [['World Bank income group', ...all.map((c) => (c.income ? esc(c.income.group[0].toUpperCase() + c.income.group.slice(1)) : muted('Not classed'))), '']] : []),
    ['Open drug and biologic trials', ...all.map((c) => n(c.trials?.total ?? 0)), ''],
    ...(usual('per_million') ? [['Open trials per million people', ...all.map((c) => (!enough(c) ? muted('Too few trials') : c.population ? `${million(c.trials.total / c.population.value * 1e6)}${alike(c) ? `<br>${muted(`Typical ${esc(c.income.group)} country: ${million(alike(c))}`)}` : ''}` : muted('No population figure'))), million(usual('per_million'))]] : []),
    share('Led by industry', (t) => t.industry / t.total, usual('industry')),
    share('Phase 1 or earlier', (t) => early(t.phase) / t.total, usual('early')),
    share('Phase 3', (t) => (t.phase.PHASE3 ?? 0) / t.total, usual('phase3')),
    ...(all.every((c) => !c.trials || 'home' in c.trials) ? [share('Sites only in this country', (t) => t.home / t.total, usual('home'))] : []),
    ...(years?.length ? [
      [`Started a year, ${years[0]} to ${years[2]}`, ...all.map((c) => (c.trends ? n(yearly(c, 0)) : '0')), ''],
      [`Started a year, ${years.at(-3)} to ${years.at(-1)}`, ...all.map((c) => (c.trends ? n(yearly(c, -3)) : '0')), ''],
      ['Change between the two', ...all.map((c) => (c.trends && sum3(c, 0) >= tax.coverage_min_trials ? signed(sum3(c, -3) / sum3(c, 0)) : muted('Too few trials'))), usual('trend') ? signed(usual('trend')) : ''],
      ...(all.every((c) => !c.trends || c.trends.home) ? [['only', 'Change in trials run only there'], ['shared', 'Change in trials shared with other countries']].map(([part, label]) => [label, ...all.map((c) => {
        const [a, b] = [0, -3].map((from) => (c.trends ? sum3(c, from, part) : 0));
        return a >= tax.coverage_min_trials ? `${signed(b / a)} ${muted(`(${n(a)} to ${n(b)})`)}` : muted('Too few trials');
      }), '']) : []),
    ] : []),
  ], 'Typical country');

  // Rows where at least one country has enough trials in the area or modality to mean something.
  const mix = !average || !all.some(enough) ? '' : [['area', tax.areas, 'Area'], ['modality', tax.modalities, 'Modality']].map(([g, items, what]) => {
    const keys = Object.keys(items).filter((k) => all.some((c) => enough(c) && (c.trials[g][k] ?? 0) >= tax.profile_rules.standout_trials));
    return keys.length ? table(what, keys.map((k) => [esc(items[k].label), ...all.map((c) => (enough(c)
      ? `${pc((c.trials[g][k] ?? 0) / c.trials.total)} ${muted(`(${n(c.trials[g][k] ?? 0)})`)}${c.profile?.focus.standouts.includes(`${g}/${k}`) ? '<br>Stands out' : ''}` : muted('Too few trials'))), pc(average[g][k] ?? 0)]), 'All trials') : '';
  }).join('');

  const questions = tax.profile_headings && all.every((c) => c.profile) ? table('Heading', Object.entries(tax.profile_headings).map(([q, label]) => [esc(label), ...all.map((c) => {
    const s = c.profile[q];
    return `${headline(s)}<div>${esc(s.note)}</div>${supported(s)}<span class="cite">Data as of ${esc(asOf(atlas, headlineSources(q, s)))}</span>`;
  })])) : '';

  // Tiers by item. Every stage or question keeps its own label, so approved never stands in for available.
  const tiers = (dim, items, axes, what) => {
    const keys = Object.keys(items).filter((i) => all.some((c) => Object.keys(axes).some((a) => c.cells?.[`${dim}/${i}/${a}`])));
    if (!keys.length) return `<p>Not assessed for ${all.length > 2 ? 'any of these countries' : 'either country'} yet.</p>`;
    return table(what, keys.map((i) => [esc(items[i].label), ...all.map((c) => {
      const has = Object.keys(axes).map((a) => [a, c.cells?.[`${dim}/${i}/${a}`]]).filter(([, x]) => x).sort((x, y) => ORDER.indexOf(x[1].tier) - ORDER.indexOf(y[1].tier));
      return has.map(([a, x]) => `<div>${esc(axes[a])}: ${esc(tax.tiers[x.tier].label)}${x.shared ? ', EU-wide' : ''}</div>`).join('') || muted('Not assessed');
    })]));
  };

  // Companies by modality, A to Z. No totals: how many are named depends on which sources cover the country.
  const makers = (c, m) => [...new Set((c.companies ?? []).filter((x) => x.makes.some((k) => k.item === m)).map((x) => x.name))];
  const firms = Object.keys(tax.modalities).filter((m) => all.some((c) => makers(c, m).length));
  const named = !firms.length ? '<p>No company is named for these countries yet.</p>' : table('Companies named as makers', firms.map((m) => [esc(tax.modalities[m].label), ...all.map((c) => {
    const list = makers(c, m), shown = list.length > 6 ? 5 : 6;
    return list.length ? `${esc(list.slice(0, shown).join('; '))}${list.length > shown ? ` ${muted(`and ${list.length - shown} more`)}` : ''}` : muted('None named');
  })]));
  const firmSources = [...new Set(all.flatMap((c) => (c.companies ?? []).flatMap((x) => x.makes.map((m) => m.source_id))))];

  // Regulators count differently, so each total keeps the sentence that says how it was counted.
  const approvals = all.every((c) => c.profile) ? table('Approvals', [['Medicines approved, and how they were counted', ...all.map((c) => {
    const lines = c.profile.treatment.lines.filter((l) => /^Approved(, EU-wide| in the US| nationally):/.test(l.text));
    return lines.length ? lines.map((l) => `<div>${esc(l.text)}<span class="cite">${l.sources.map((id) => esc(sources[id].name)).join('; ')}, data as of ${esc(asOf(atlas, l.sources))}</span></div>`).join('') : muted('No approval list collected yet');
  })]]) : '';

  el.innerHTML = `<div class="wide"><button id="back">Back</button><h2>${esc(new Intl.ListFormat('en-GB').format(all.map((c) => c.name)) || 'Compare countries')}</h2>
    <form id="add">${picked.length < MOST ? `<label for="other">${picked.length ? 'Compare with' : 'First country'} </label><span class="pick"><input id="other" placeholder="Type a name"></span> <button>Add</button>` : `<span class="muted">Up to ${MOST} countries.</span>`}
      ${picked.length > 1 ? picked.map((k, i) => `<button type="button" data-drop="${i}">Remove ${esc(all[i].name)}</button>`).join(' ') : ''}<span id="nomatch" role="status"></span></form>
    ${picked.length < 2 ? `<p>Choose ${picked.length ? 'a second country to see both' : `two or ${MOST} countries to see them`} side by side.</p>` : `
    <p class="muted">The same facts for each country, in the order you chose them. More evidence can mean more searching, not more capability, so read a gap as a gap in this site.</p>
    ${differs(atlas, picked, table)}
    <h3>At a glance</h3>${questions || '<p>Profiles arrive with the next data build.</p>'}
    <h3>From trial to product</h3>${table('Modality', chainRows(atlas, all))}
    <p class="cite">Trials: ClinicalTrials.gov, data as of ${date('ctgov')}. They never count as evidence of making. DS is drug substance and DP is drug product, each at its best grade, clinical or commercial. Atlas records, data as of ${esc(day(atlas.built_at.slice(0, 10)))}.</p>
    <h3>Clinical research</h3>${trials}
    ${mix ? `<h3>What each country’s trials are about</h3><p class="muted">Share of the country’s own trials, with the number in brackets. A trial can fall in several rows or none, and keyword tags miss some.</p>${mix}` : ''}
    <p class="cite">ClinicalTrials.gov, data as of ${date('ctgov')}. Percentages need at least ${tax.coverage_min_trials} trials. The typical country is the middle one of all countries with that many. “All trials” pools every country’s listings.${usual('per_million') ? ` Population: World Bank, data as of ${date('wb_population')}.` : ''}${sources.wb_income ? ` Income groups: World Bank, data as of ${date('wb_income')}.` : ''}</p>
    <h3>Manufacturing evidence</h3>${tiers('modality', tax.modalities, tax.modality_axes, 'Modality')}
    ${table('Sites', [['Registered with FDA to supply the US', ...all.map((c) => (c.decrs ? n(c.decrs.sites) : 'None listed'))]])}
    <p class="cite">Atlas records, data as of ${esc(day(atlas.built_at.slice(0, 10)))}. FDA registration, data as of ${date('fda_decrs')}; it names no modality and is not approval.</p>
    ${named}
    <p class="cite">${firmSources.length ? `${firmSources.map((id) => esc(sources[id].name)).join('; ')}, data as of ${esc(asOf(atlas, firmSources))}. ` : ''}Names run A to Z. More names can mean better sources, not more makers. Open a country for the products.</p>
    ${atlas.trade ? `<h3>What crosses the border?</h3>${table(`Pharma trade, ${atlas.trade.years.at(-1)}`, tradeRows(atlas, all))}
    <p class="cite">${esc(sources.baci.name)}, data as of ${esc(sources.baci.data_as_of)}. Trade shows goods crossing a border. It does not show where they were made, and exports can include goods passed through.</p>` : ''}
    <h3>Treatment evidence</h3>${approvals}<p class="muted">Do not compare the approval totals with each other. Each regulator’s list covers different years and products.</p>${tiers('treatment', tax.areas, tax.treatment_axes, 'Area')}
    <p class="cite">Atlas records, data as of ${esc(day(atlas.built_at.slice(0, 10)))}. Open a country to read each record and its date.</p>`}</div>`;

  el.querySelector('#back').onclick = onBack;
  const say = (t) => { el.querySelector('#nomatch').textContent = t; };
  const other = el.querySelector('#other');
  const box = other && attach(other, { search, kinds: ['country'],
    onPick: ({ id }) => (picked.includes(id) ? say('That country is already here.') : onChange([...picked, id])),
    onMiss: (typed) => say(`No country matches “${typed}”.`) });
  el.querySelector('#add').onsubmit = (e) => { e.preventDefault(); box?.enter(); };
  for (const b of el.querySelectorAll('[data-drop]')) b.onclick = () => onChange(picked.filter((_, i) => i !== Number(b.dataset.drop)));
}
