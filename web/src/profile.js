// The country profile: the same six questions for every country. The sentences come from pipelines/insight.py.
import { day, esc } from './text.js';

// "31 Dec 2026", or a range when a section draws on sources of different ages.
export function asOf(atlas, ids) {
  const dates = [...new Set(ids)].map((id) => atlas.sources[id]?.data_as_of).filter((d) => /^\d{4}/.test(d)).sort();
  const a = dates[0] ?? atlas.built_at.slice(0, 10), b = dates.at(-1) ?? a;
  return a === b ? day(a) : `${day(a)} to ${day(b)}`;
}
export const used = (s) => s.lines.flatMap((l) => l.sources);

// Short form at the top of the panel. An atlas saved before profiles existed simply has none.
export function glance(atlas, c) {
  const questions = atlas.taxonomy.profile_questions;
  if (!c.profile || !questions) return '';
  return `<h3>At a glance</h3><dl class="glance">${Object.entries(questions).map(([q, label]) => {
    const s = c.profile[q];
    return `<dt>${esc(label)}</dt><dd class="${s.status}">${esc(s.short)} <span class="muted">Data as of ${esc(asOf(atlas, q === 'research' ? s.lines[0].sources : used(s)))}.</span></dd>`;
  }).join('')}</dl><button id="full">Read the full profile</button> <button id="versus">Compare</button>`;
}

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
  return `<details><summary>All ${rows.length} areas and modalities with at least ${rules.standout_trials} trials</summary><div class="scroll"><table><thead><tr><th scope="col">Area or modality</th><th scope="col" class="n">Trials</th><th scope="col" class="n">Share here</th><th scope="col" class="n">Average</th><th scope="col">Stands out</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row">${esc(r.label)}</th><td class="n">${r.n.toLocaleString('en-GB')}</td><td class="n">${pc(r.share)}</td><td class="n">${pc(r.usual)}</td><td>${r.out ? 'Yes' : 'No'}</td></tr>`).join('')}</tbody></table></div>
    <p class="muted">A trial can count under several areas and modalities, or none. Tags are keyword matches and miss some trials.</p></details>`;
}

// Trials started in each of the last ten full years.
function byYear(atlas, c) {
  const years = atlas.trend_years, started = c.trends?.started;
  if (!years?.length || !started) return '';
  const top = Math.max(...started);
  return `<details open><summary>Drug and biologic trials started each year</summary>${years.map((y, i) => `<div class="bar"><span>${y}</span><b style="width:${(100 * started[i]) / top}%"></b><span>${started[i].toLocaleString('en-GB')}</span></div>`).join('')}
    <p class="muted">All trials with a site here except withdrawn ones, whether or not still open. Late registration can still raise the latest years, and changes in registration habits can look like changes in research.</p></details>`;
}

export function renderProfile(el, atlas, iso3, onBack) {
  const c = atlas.countries[iso3];
  const { sources, taxonomy: tax } = atlas;
  const cite = (ids) => ids.map((id) => `<a href="${esc(sources[id].url)}" target="_blank" rel="noopener">${esc(sources[id].name)}</a>, data as of ${esc(day(sources[id].data_as_of))}`).join('; ');
  const sections = c.profile && tax.profile_questions ? Object.entries(tax.profile_questions).map(([q, label]) => {
    const s = c.profile[q];
    const cites = s.lines.map((l) => (l.sources.length ? cite(l.sources) : `Atlas records, data as of ${esc(day(atlas.built_at.slice(0, 10)))}`));
    // Neighbouring lines with the same source share one citation, under the last of them.
    return `<section><h3>${esc(label)}</h3>${s.lines.map((l, i) => `<p>${esc(l.text)}${cites[i] === cites[i + 1] ? '' : `<span class="cite">${cites[i]}</span>`}</p>`).join('')}${q === 'research' ? byYear(atlas, c) : ''}${q === 'focus' ? shares(atlas, c) : ''}</section>`;
  }).join('') : '<p>The profile arrives with the next data build.</p>';
  el.innerHTML = `<div><button id="back">Back</button><h2>${esc(c.name)}</h2>
    <p class="muted">Every country gets the same six questions, answered by fixed rules from public sources. This is an indicative picture, not a score or a ranking. It sharpens as sources are added.</p>${sections}</div>`;
  el.querySelector('#back').onclick = onBack;
}
