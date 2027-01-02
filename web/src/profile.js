// The country profile: the same questions for every country. The sentences come from pipelines/insight.py.
import { bars, chip, matrix, missed, openRecords, PHASES, terms } from './records.js';
import { drawGlance, glance } from './glance.js';
import { companyList } from './companies.js';
import { allTrials } from './registry.js';
import { strips } from './strips.js';
import { day, esc } from './text.js';
import { tradeProfile } from './trade.js';
import { hover, the } from './visuals.js';

// "31 Dec 2026", or a range when a section draws on sources of different ages.
export function asOf(atlas, ids) {
  const dates = [...new Set(ids)].map((id) => atlas.sources[id]?.data_as_of).filter((d) => /^\d{4}/.test(d)).sort();
  const a = dates[0] ?? atlas.built_at.slice(0, 10), b = dates.at(-1) ?? a;
  return a === b ? day(a) : `${day(a)} to ${day(b)}`;
}
const used = (s) => s.lines.flatMap((l) => l.sources);
// The research headline rests on its first line only; later lines add population and articles.
// Sources under a statement. More than two fold into a line that still gives the count and the date.
export function citing(atlas, ids) {
  if (!ids.length) return `<span class="cite">Atlas records, data as of ${esc(day(atlas.built_at.slice(0, 10)))}</span>`;
  const all = ids.map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>, data as of ${esc(day(atlas.sources[id].data_as_of))}`);
  return ids.length < 3 ? `<span class="cite">${all.join('; ')}</span>` : `<details class="cite"><summary>${ids.length} sources, data as of ${esc(asOf(atlas, ids))}</summary>${all.join('; ')}</details>`;
}
export const headlineSources = (q, s) => (q === 'research' ? s.lines[0].sources : used(s));

// Every area and modality with enough trials, so the reader can see what falls short of standing out.
function shares(atlas, c) {
  const { taxonomy: tax, average } = atlas;
  const t = c.trials, rules = tax.profile_rules;
  if (!t || t.total < tax.coverage_min_trials) return '';
  const rows = [['area', tax.areas], ['modality', tax.modalities]].flatMap(([group, items]) => Object.entries(t[group])
    .filter(([k, n]) => n >= rules.standout_trials && average[group][k])
    .map(([k, n]) => ({ label: items[k].label, n, share: n / t.total, usual: average[group][k], out: c.profile.focus.standouts.includes(`${group}/${k}`) })))
    .sort((a, b) => b.share / b.usual - a.share / a.usual);
  if (!rows.length) return '';
  const pc = (x) => `${(100 * x).toFixed(1)}%`;
  const top = Math.max(...rows.flatMap((r) => [r.share, r.usual]));
  // The same two shares as the columns beside it: the bar is this country, the mark is all trials.
  const gauge = (r) => `<span class="gauge" aria-hidden="true"><b style="width:${(100 * r.share) / top}%"></b><i style="left:${(100 * r.usual) / top}%"></i></span>`;
  return `<details><summary>All ${rows.length} areas and modalities with at least ${rules.standout_trials} trials</summary><div class="scroll"><table><thead><tr><th scope="col">Area or modality</th><th scope="col" class="n">Trials</th><th scope="col" class="n">Share here</th><th scope="col" class="n">All trials</th><th scope="col">Stands out</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row">${esc(r.label)}${gauge(r)}</th><td class="n">${r.n.toLocaleString('en-GB')}</td><td class="n">${pc(r.share)}</td><td class="n">${pc(r.usual)}</td><td>${r.out ? 'Yes' : 'No'}</td></tr>`).join('')}</tbody></table></div>
    <p class="muted">Each bar is the share here, and the black mark is the share of all trials. A trial can count under several areas and modalities, or none. Tags are keyword matches and miss some trials.</p></details>`;
}

// What people die of beside what trials study. Two shares of different things, so never one number.
function causes(atlas, c) {
  const { taxonomy: tax, average, burden } = atlas;
  const t = c.trials, d = c.who_deaths;
  if (!burden?.length || !d || !t || t.total < tax.coverage_min_trials) return '';
  const pc = (x) => `${(100 * x).toFixed(1)}%`;
  const row = (b) => `<tr><th scope="row">${esc(b.label)}</th><td class="n">${pc(d[b.key])}<div class="muted">typical ${pc(b.typical)}</div></td><td>${b.areas.map((k) => `<div>${esc(tax.areas[k].label)}: ${pc((t.area[k] ?? 0) / t.total)} <span class="muted">(all trials ${pc(average.area[k] ?? 0)})</span></div>`).join('')}</td></tr>`;
  const year = atlas.sources.who_deaths.data_as_of;
  return `<details><summary>Trials here beside causes of death</summary><div class="scroll"><table><thead><tr><th scope="col">Cause of death</th><th scope="col" class="n">Share of deaths, ${esc(year)}</th><th scope="col">Nearest trial areas: share of open trials here</th></tr></thead><tbody>${burden.map(row).join('')}</tbody></table></div>
    <p class="muted">Deaths are not the same as need: illness that disables without killing does not show. Trials here can also serve patients elsewhere. “Typical” is the middle country of those with at least ${tax.coverage_min_trials} open trials. Trial areas only roughly match WHO’s causes: metabolic and endocrine is wider than diabetes, and a trial can count in several areas. ${esc(year)} is the latest year WHO gives for most countries.</p>
    <p class="cite">${cite(atlas, ['who_deaths', 'ctgov'])}</p></details>`;
}

// Trials started in each of the last ten full years.
function byYear(atlas, c) {
  const years = atlas.trend_years, started = c.trends?.started, home = c.trends?.home;
  if (!years?.length || !started) return '';
  const top = Math.max(...started);
  return `<details open><summary>Drug and biologic trials started each year</summary>${years.map((y, i) => `<div class="bar years"><span>${y}</span><b style="width:${(100 * started[i]) / top}%${home ? `;--home:${(100 * home[i]) / (started[i] || 1)}%` : ''}"></b><span>${started[i].toLocaleString('en-GB')}${home ? ` (${home[i].toLocaleString('en-GB')} only here)` : ''}</span></div>`).join('')}
    <p class="muted">${home ? 'The darker part of each bar is trials with sites only here. The lighter part also runs in other countries. ' : ''}All trials with a site here except withdrawn ones, whether or not still open. Late registration can still raise the latest years, and changes in registration habits can look like changes in research.</p></details>`;
}

// Trials on a country's own register that ClinicalTrials.gov misses, by start year.
const OWN_REGISTERS = {
  umin: ['Japan’s UMIN register', 'Trials of a medicine or vaccine in Japan, by planned start,', 'The type of trial is what the sponsor chose, and area and modality are keyword matches. The fall does not by itself mean less research: since 2018 many trials must go on another register, jRCT, which is not counted here. We picked out, matched and counted these trials; UMIN did not.'],
  anzctr: ['the Australian New Zealand register', 'Trials of a medicine or vaccine with a site here, by start,', 'The type of trial is what the sponsor chose, and some test supplements or devices. Area and modality are keyword matches. A trial in both countries counts on both pages. We picked out, matched and counted these trials; ANZCTR did not.'],
};
function ownRegister(atlas, c) {
  return Object.entries(OWN_REGISTERS).map(([id, [name, which, limits]]) => {
    const u = atlas.sources[id] && c[id], years = atlas[`${id}_years`], tax = atlas.taxonomy;
    if (!u || !years?.length) return '';
    const top = Math.max(...u.started);
    return `<details><summary>Trials on ${name}, not found on ClinicalTrials.gov</summary>${years.map((y, i) => `<div class="bar years"><span>${y}</span><b style="width:${(100 * u.started[i]) / top}%"></b><span>${u.started[i].toLocaleString('en-GB')}</span></div>`).join('')}
    <h4>Area</h4>${bars(u.area, (k) => tax.areas[k].label, u.total)}<h4>Modality</h4>${bars(u.modality, (k) => tax.modalities[k].label, u.total)}
    <p class="muted">${which} that we could not find on ClinicalTrials.gov. ${limits} Some are also among the published trials under Clinical research, so do not add the two. They count towards no grade, band or trend.</p>
    <p class="cite">${cite(atlas, [id])}</p></details>`;
  }).join('');
}

// Trials South Korea's regulator approved: its own total beside ClinicalTrials.gov's, not an addition to it.
const STAGES = { 0: 'Phase 0', 1: 'Phase 1', '1/2': 'Phase 1/2', '1/3': 'Phase 1/3', 2: 'Phase 2', '2/3': 'Phase 2/3', 3: 'Phase 3', '3/4': 'Phase 3/4', 4: 'Phase 4', investigator: 'Investigator’s own, phase not given', extension: 'Extension', other: 'Other' };
const STAGE_ORDER = ['0', '1', '1/2', '2', '1/3', '2/3', '3', '3/4', '4', 'investigator', 'extension', 'other'];
function koreaTrials(atlas, c) {
  const found = atlas.sources.mfds_trials && c.korea_trials?.years;
  if (!found) return '';
  const years = Object.keys(found).sort(), last = years.at(-1), top = Math.max(...years.map((y) => found[y].trials)), n = (x) => x.toLocaleString('en-GB');
  return `<details><summary>Trials approved by South Korea’s regulator each year</summary>${years.map((y) => `<div class="bar years"><span>${y}</span><b style="width:${(100 * found[y].trials) / top}%;--home:${(100 * found[y].home) / found[y].trials}%"></b><span>${n(found[y].trials)} (${n(found[y].home)} developed here)</span></div>`).join('')}
    <p class="muted">The darker part of each bar is medicines the regulator lists as developed in South Korea. The lighter part was developed abroad.</p>
    <h4>Phase, ${last}</h4>${bars(found[last].phase, (k) => STAGES[k] ?? k, found[last].trials, STAGE_ORDER)}
    <p class="muted">Trials of medicines by approval date, whether or not they went ahead. Not counted: ${n(found[last].bioequivalence)} bioequivalence studies in ${last}, which test a copy of a medicine against the original. Some phase 1 trials also only compare versions of a medicine. Many of these trials are on ClinicalTrials.gov too, and the list gives no shared number, so do not add the two. They count towards no grade, band or trend.</p>
    <p class="cite">${cite(atlas, ['mfds_trials'])}</p></details>`;
}

// Whose inspections of medicine makers the EU accepts. Having no entry is not a judgement on a country's inspections.
function accepted(atlas, c, fold) {
  if (!c.recognition) return '';
  const lines = c.recognition.map((r) => `<p>${esc(r.text)}<span class="cite"><a href="${esc(r.record_url)}" target="_blank" rel="noopener">${esc(atlas.sources[r.source_id].name)}</a>, data as of ${esc(day(atlas.sources[r.source_id].data_as_of))}</span></p>`).join('');
  return fold('Whose GMP inspections are accepted', `${lines || `<p>In none of the EU agreements or lists read here. That says nothing about how well its regulator inspects.<span class="cite">${cite(atlas, ['ema_mra', 'ec_api_list'])}</span></p>`}
    <p class="muted">GMP is good manufacturing practice. Only links with the EU and the UK are read here; other agreements exist. They say nothing about any one plant. Regulators also join the PIC/S scheme, which aligns how they inspect. Its site limits reuse, so membership is not shown here: see <a href="https://picscheme.org/en/members" target="_blank" rel="noopener">the members on the PIC/S site</a>.</p>`);
}

// How large the industry is in jobs and money. On a country's own page only, and never a ranking.
function industry(atlas, c, fold) {
  const e = atlas.sources.eurostat_industry && c.industry_eurostat, o = atlas.sources.oecd_industry && c.industry_oecd;
  if (!e && !o) return '';
  const n = (x) => Math.round(x).toLocaleString('en-GB');
  const dollars = (v) => `US$${v < 10 ? v.toFixed(1) : n(v)} million`;
  const row = (label, from, x, text, share, of) => `<tr><th scope="row">${label}<div class="muted">${from}</div></th><td>${x ? `${text(x.value)}${share && share.year === x.year ? `<div class="muted">${share.value.toFixed(1)}% of ${of}</div>` : ''}` : '<span class="muted">Not published for recent years</span>'}</td><td>${x ? `${x.year}${x.estimate ? '<div class="muted">Estimate</div>' : ''}` : ''}</td></tr>`;
  const body = [
    e && row('People employed', 'Eurostat', e.people, n, e.people_share, 'all manufacturing jobs'), o?.people && row('People employed', 'OECD', o.people, n),
    e && row('Value added', 'Eurostat', e.value, (v) => `€${n(v)} million`, e.value_share, 'all manufacturing'), e && row('Companies', 'Eurostat', e.companies, n),
    o?.research && row('Research spending by firms in this industry', 'OECD', o.research, dollars), o?.research_for && row('Research spending by any firm, for this industry', 'OECD', o.research_for, dollars),
  ].filter(Boolean).join('');
  return fold('Size of the industry', `<div class="scroll"><table><thead><tr><th scope="col">Pharmaceutical manufacturing</th><th scope="col">Figure</th><th scope="col">Year</th></tr></thead><tbody>${body}</tbody></table></div>
    <p class="muted">All medicines together, so this does not show which kinds are made. Firms count under their main activity: research firms and wholesalers sit elsewhere, and people employed need not work in a plant. Some offices keep figures confidential when few firms report.${e && o?.people ? ' Eurostat and the OECD count jobs in different ways, so both are shown.' : ''}${o?.research || o?.research_for ? ' Research spending is adjusted for price levels between countries.' : ''}</p>
    <p class="cite">${cite(atlas, [e && 'eurostat_industry', o && 'oecd_industry'].filter(Boolean))}</p>`);
}

// Inventions, over two five-year periods. On a country's own page only, and never a ranking.
function patents(atlas, c, fold) {
  const p = atlas.sources.oecd_patents && c.patents, y = atlas.patent_years;
  if (!p || !y) return '';
  const n = (v) => (v === 0 ? 'None' : v < 1 ? 'Less than 1' : Math.round(v).toLocaleString('en-GB'));
  const body = [['pharma', 'Pharmaceuticals'], ['biotech', 'Biotechnology']].filter(([k]) => p[k])
    .map(([k, label]) => `<tr><th scope="row">${label}</th>${p[k].map((v) => `<td class="n">${n(v)}</td>`).join('')}</tr>`).join('');
  return fold('Patent applications in pharma and biotech', `<div class="scroll"><table><thead><tr><th scope="col">Field</th><th scope="col" class="n">${y[0]} to ${y[1]}</th><th scope="col" class="n">${y[2]} to ${y[3]}</th></tr></thead><tbody>${body}</tbody></table></div>
    <p class="muted">International (PCT) applications with an inventor living here, counted by the year filed. When inventors live in several countries, each country gets a share. An application can count in both fields, so do not add them. Applications made only to a national office are missing, which can hide much of the work in some countries. Patents show invention, not manufacturing or access to treatment, and count towards no grade or band.</p>
    <p class="cite">${cite(atlas, ['oecd_patents'])}</p>`);
}

// Trials reported in papers under a number from another register.
function otherRegisters(atlas, c, fold) {
  const p = atlas.sources.epmc_trials && c.published_trials, tax = atlas.taxonomy;
  if (!p) return '';
  const top = Object.entries(p.register).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${esc(atlas.trial_registers[k])}: ${n.toLocaleString('en-GB')}`).join('. ');
  return fold('Published trials from other registers', `<p>${top}.</p>
    ${Object.keys(p.area).length ? `<h4>Area</h4>${bars(p.area, (k) => tax.areas[k].label, p.total)}` : ''}${Object.keys(p.modality).length ? `<h4>Modality</h4>${bars(p.modality, (k) => tax.modalities[k].label, p.total)}` : ''}
    <h4>${p.total > p.latest.length ? `The ${p.latest.length} newest papers` : 'The papers'}</h4><ul>${p.latest.map((x) => `<li><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title)}</a> <span class="muted">${esc(x.id)}, ${esc(day(x.date))}</span></li>`).join('')}</ul>
    <p class="muted">Found by rule in paper titles and abstracts, which makes a few mistakes. A trial can fall in several areas and modalities, or none. Trials not yet published, and papers that do not print the number in the abstract, are missing. These trials count towards no grade or band.</p>
    <p class="cite">${cite(atlas, ['epmc_trials'])}</p>`);
}

// The counts and records behind each answer, folded away.
function behind(atlas, c, q) {
  const { taxonomy: tax } = atlas;
  const t = c.trials;
  const fold = (title, inner) => `<details><summary>${title}</summary>${inner}</details>`;
  if (q === 'research' && !t?.total) return otherRegisters(atlas, c, fold) + patents(atlas, c, fold);
  if (q === 'research') {
    return allTrials(c) + fold('Trials by phase, area and modality', `<h4>Phase</h4>${bars(t.phase, (k) => PHASES[k] ?? k, t.total, Object.keys(PHASES))}
      <h4>Area</h4>${bars(t.area, (k) => tax.areas[k].label, t.total)}<h4>Modality</h4>${bars(t.modality, (k) => tax.modalities[k].label, t.total)}
      <p class="muted">Area and modality are keyword matches: a trial can fall in several or none.${missed(tax.tag_check)}${t.other ? ` Not counted: ${t.other.toLocaleString('en-GB')} open trials of devices, surgery, behaviour and other non-drug interventions.` : ''}</p>`) + otherRegisters(atlas, c, fold) + patents(atlas, c, fold);
  }
  if (q === 'focus') return shares(atlas, c) + causes(atlas, c);
  if (q === 'trend') return byYear(atlas, c) + ownRegister(atlas, c) + koreaTrials(atlas, c);
  const key = `<div class="key">${['T1', 'T2', 'T3', 'T0', 'NA'].map((k) => chip(tax, k)).join('')}</div>`;
  const note = '<p class="muted">Press a tier to read its records. Research activity counts open trials and shows neither manufacturing nor access to treatment.</p>';
  if (q === 'manufacturing') {
    return fold('Companies named as makers', companyList(atlas, c)) + industry(atlas, c, fold) + fold('Records by modality', `${note}${matrix(atlas, c, 'modality', tax.modalities, tax.modality_axes)}${key}${terms(tax, 'modality')}
      ${c.decrs ? `<p class="muted">Of the US-registered sites, ${c.decrs.api.toLocaleString('en-GB')} list API manufacture and ${c.decrs.other.toLocaleString('en-GB')} list other drug manufacture. A site can list both. Sites serving only other markets are not registered.</p>` : ''}`);
  }
  if (q === 'treatment') return fold('Records by disease area', `${note}${matrix(atlas, c, 'treatment', tax.areas, tax.treatment_axes)}${key}${terms(tax, 'treatment')}`);
  if (q === 'regulator') return (c.regulatory.length ? `<p class="muted">${c.regulatory.map((r) => `${esc(r.authority)}: announced ${esc(day(r.listed))}.${r.note ? ` ${esc(r.note)}.` : ''}`).join(' ')}</p>` : '') + accepted(atlas, c, fold);
  return '';
}

const cite = (atlas, ids) => ids.map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>, data as of ${esc(day(atlas.sources[id].data_as_of))}`).join('; ');

// How far to trust a heading, in words, with the reason. It rates the evidence, not the country.
const LEVEL = { well: 'Well supported', partly: 'Partly supported', thin: 'Thin evidence' };
export const supported = (s) => (LEVEL[s.support] ? `<div class="support"><b>${LEVEL[s.support]}</b>: ${esc(s.why)}</div>` : '');

// The headline, or one line for each part where a heading has several answers that must not be merged.
export const headline = (s) => (s.parts?.length ? `<ul class="parts">${s.parts.map((p) => `<li><em>${esc(p.label)}</em> ${esc(p.text)}</li>`).join('')}</ul>` : `<strong>${esc(s.headline)}</strong>`);

// One answer in full: headline, sentences with their sources, and the folded counts. The profile and the sidebar share it.
export function answer(atlas, c, q) {
  const s = c.profile[q];
  const why = s.reasons?.length ? `<h4>Published reasons</h4>${s.reasons.map((r) => `<p>${esc(r.summary)}<span class="cite"><a href="${esc(r.record_url)}" target="_blank" rel="noopener">${esc(atlas.sources[r.source_id].name)}</a>, data as of ${esc(day(r.record_date))}</span></p>`).join('')}<p class="muted">Each is one source’s account, not proof of cause. Other reasons may apply.</p>` : '';
  const cites = s.lines.map((l) => citing(atlas, l.sources));
  // Neighbouring lines with the same source share one citation, under the last of them.
  return `${s.parts?.length ? headline(s) : `<p class="headline">${esc(s.headline)}</p>`}${supported(s)}${s.lines.map((l, i) => `<p class="${cites[i] === cites[i + 1] ? '' : 'sourced'}">${esc(l.text)}</p>${cites[i] === cites[i + 1] ? '' : cites[i]}`).join('')}${why}${behind(atlas, c, q)}`;
}

// What the headings add up to, in the same order for every country. Written by the pipeline's fixed rules.
export function conclusion(atlas, c) {
  if (!c.conclusion?.length) return '';
  const ids = [...new Set(c.conclusion.flatMap((x) => x.sources))];
  return `<section class="conclusion"><h3>In short</h3>${c.conclusion.map((x) => `<p>${esc(x.text)}</p>`).join('')}<p class="cite">Written by fixed rules from the sections below. Data as of ${esc(asOf(atlas, ids))}.</p></section>`;
}

// To the chart of EU biologics that rest on this country, where EMA documents name a maker here.
const rests = (c, iso3) => (c.companies?.some((x) => x.makes.some((m) => m.source_id === 'ema_sites')) ? `<p><a href="#view=charts&off=${iso3}">Which EU biologics rest on ${esc(the(c.name))}?</a></p>` : '');

export function renderProfile(el, atlas, iso3, onBack, { shapes, onTrade, onCountry }) {
  const c = atlas.countries[iso3];
  const { taxonomy: tax } = atlas;
  const sections = c.profile && tax.profile_questions ? Object.entries(tax.profile_questions).map(([q, label]) => `<section><h3>${esc(label)}</h3>${answer(atlas, c, q)}${q === 'manufacturing' ? rests(c, iso3) : ''}</section>`).join('') : '<p>The profile arrives with the next data build.</p>';
  const ids = [...new Set([...Object.values(c.profile ?? {}).flatMap(used), ...Object.values(c.cells ?? {}).flatMap((x) => x.evidence.map((e) => e.source_id)), ...(c.trade ? ['baci'] : []), ...(c.profile?.trend?.reasons ?? []).map((r) => r.source_id)])];
  const every = ids.length ? `<h3>Sources</h3><details><summary>${ids.length} source${ids.length === 1 ? '' : 's'} used for this country</summary><ul>${ids.map((id) => `<li>${cite(atlas, [id])}</li>`).join('')}</ul></details>` : '';
  el.innerHTML = `<div class="wide country"><button id="back">Back</button>${glance(atlas, iso3)}${conclusion(atlas, c)}<p class="muted">Every country gets the same questions, answered by fixed rules from public sources. This is an indicative picture, with no scores or positions. It sharpens as sources are added.</p>${sections}${strips(atlas, iso3)}${tradeProfile(atlas, c)}${every}</div>`;
  el.querySelector('#back').onclick = onBack;
  hover(el.firstElementChild);
  drawGlance(el, atlas, shapes, iso3, onCountry);
  for (const b of el.querySelectorAll('[data-trade]')) b.onclick = () => onTrade(b.dataset.trade);
  for (const b of el.querySelectorAll('[data-iso]')) b.onclick = () => onCountry(b.dataset.iso);
  openRecords(el, atlas, c);
}
