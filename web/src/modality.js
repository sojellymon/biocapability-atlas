// One modality at a time: how it is moving, where it is tested and made, and who supplies it. Then which countries research it, which have manufacturing evidence, and where evidence is missing.
import { asOf } from './profile.js';
import { esc } from './text.js';

const ORDER = ['T1', 'T2', 'T3'];

const n = (x) => x.toLocaleString('en-GB');
const sum = (list) => list.reduce((a, b) => a + b, 0);

// The pipeline's sentences, with a source under each run of lines that share one, and a bar for each year.
function answers(atlas, found, item) {
  const { headings, years, items } = found, mine = items[item];
  const cite = (ids) => (ids.length ? `<span class="cite">${ids.map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>`).join('; ')}, data as of ${esc(asOf(atlas, ids))}</span>` : '');
  const top = mine.started && Math.max(...mine.started);
  const bars = top ? `<details open><summary>Trials started each year, worldwide</summary>${years.map((y, i) => `<div class="bar years"><span>${y}</span><b style="width:${(100 * mine.started[i]) / top}%"></b><span>${n(mine.started[i])}</span></div>`).join('')}<p class="muted">Each trial counts once. Tags are keyword matches and miss some trials. Late registration can still raise the latest years.</p></details>` : '';
  return Object.entries(headings).filter(([q]) => mine.answers[q]).map(([q, title]) => {
    const lines = mine.answers[q];
    return `<section><h3>${esc(title)}</h3>${lines.map((l, i) => `<p>${esc(l.text)}${String(l.sources) === String(lines[i + 1]?.sources) ? '' : cite(l.sources)}</p>`).join('')}${q === 'moving' ? bars : ''}${q === 'supplied' ? leaning(atlas, found, item) : ''}${q === 'concentrated' ? '<p><a href="#view=charts">What if one country stopped making?</a></p>' : ''}</section>`;
  }).join('');
}

// Each importing country under its largest supplier. Suppliers and importers run A to Z, with no values, so it shows a pattern and not a ranking.
const FEW = 3; // suppliers that lead for fewer countries than this share one group
function leaning(atlas, found, item) {
  const group = found.items[item].group, pairs = Object.entries(found.suppliers?.[group] ?? {});
  if (!pairs.length) return '';
  const name = (k) => atlas.countries[k]?.name ?? atlas.trade.other_places[k] ?? k, az = (ks) => ks.sort((a, b) => name(a).localeCompare(name(b)));
  const by = Map.groupBy ? Map.groupBy(pairs, ([, s]) => s) : pairs.reduce((m, p) => m.set(p[1], [...(m.get(p[1]) ?? []), p]), new Map());
  const main = az([...by.keys()].filter((s) => by.get(s).length >= FEW)), rest = az([...by.keys()].filter((s) => by.get(s).length < FEW));
  const tiles = (ks, say = () => '') => `<div class="tiles">${az(ks).map((k) => `<button data-iso="${esc(k)}">${esc(name(k))}${say(k)}</button>`).join('')}</div>`;
  const box = (s) => `<h4>${esc(name(s))} <span class="muted">largest supplier to ${by.get(s).length}</span></h4>${tiles(by.get(s).map(([k]) => k))}`;
  return `<details open class="leaning"><summary>Who leans on whom: ${esc(atlas.taxonomy.trade_groups[group].label.toLowerCase())}</summary>
    <p class="muted">Each of the ${pairs.length} importing countries sits under its largest supplier by value in ${atlas.trade.years.at(-1)}, whatever that supplier’s share. Suppliers run A to Z. A supplier may pass on goods made elsewhere. Countries importing under $1 million are left out.</p>
    ${main.map(box).join('')}${rest.length ? `<h4>Other suppliers <span class="muted">each the largest for one or two countries</span></h4>${tiles(rest.flatMap((s) => by.get(s).map(([k]) => k)), (k) => ` <small>from ${esc(name(found.suppliers[group][k]))}</small>`)}` : ''}</details>`;
}

// Every modality in the menu's order, so nothing reads as a ranking.
function sideBySide(atlas, { years, all, items }) {
  const change = (s, sure) => { const r = sum(s.slice(-3)) / sum(s.slice(0, 3)); return !sure ? '<span class="muted">No clear change</span>' : r >= 2 ? `${r.toFixed(1)} times` : `${r >= 1 ? '+' : '−'}${Math.abs(Math.round(100 * (r - 1)))}%`; };
  const row = (label, x, sure, rest) => `<tr><th scope="row">${label}</th><td class="n">${x ? n(sum(x.slice(0, 3))) : ''}</td><td class="n">${x ? n(sum(x.slice(-3))) : ''}</td><td class="n">${x ? change(x, sure) : '<span class="muted">Not tagged</span>'}</td>${rest.map((v) => `<td class="n">${v}</td>`).join('')}</tr>`;
  return `<details><summary>All modalities side by side</summary><div class="scroll"><table><thead><tr><th scope="col">Modality</th><th scope="col" class="n">Trials started, ${years[0]} to ${years[2]}</th><th scope="col" class="n">${years.at(-3)} to ${years.at(-1)}</th><th scope="col" class="n">Change</th><th scope="col" class="n">Countries with a drug substance record</th><th scope="col" class="n">With a drug product record</th><th scope="col" class="n">Companies named</th></tr></thead><tbody>
    ${Object.entries(items).map(([k, x]) => row(`<button class="link" data-modality="${esc(k)}">${esc(atlas.taxonomy.modalities[k].label)}</button>`, x.started, x.clear, [x.ds, x.dp, x.companies])).join('')}
    ${all.length ? row('All drug and biologic trials', all, true, ['', '', '']) : ''}</tbody></table></div>
    <p class="muted">A trial can count under several modalities, or none. Countries and companies are those on record here, so a low number can be a gap in this site.</p></details>`;
}

export function renderModality(el, atlas, item, { analysis, onPick, onCountry, onBack, onGrid }) {
  const { taxonomy: tax } = atlas;
  const items = tax.modalities, axes = tax.modality_axes;
  const least = tax.profile_rules?.standout_trials ?? 10;
  const label = items[item].label;
  const rows = Object.entries(atlas.countries).map(([iso3, c]) => {
    const cells = Object.keys(axes).map((a) => [a, c.cells?.[`modality/${item}/${a}`]]).filter(([, x]) => x);
    return {
      iso3, name: c.name, trials: c.activity?.[`modality/${item}`]?.trials ?? 0, ids: cells.flatMap(([, x]) => x.sources),
      made: cells.filter(([, x]) => x.records).sort((a, b) => ORDER.indexOf(a[1].tier) - ORDER.indexOf(b[1].tier)),
      empty: cells.filter(([, x]) => !x.records),
    };
  }).sort((a, b) => a.name.localeCompare(b.name)); // by name, so the list never reads as a ranking
  const active = (r) => r.trials >= least;
  const both = rows.filter((r) => active(r) && r.made.length);
  const missing = rows.filter((r) => active(r) && !r.made.length);
  const made = rows.filter((r) => !active(r) && r.made.length);
  const few = rows.filter((r) => r.trials && !active(r) && !r.made.length).length;
  const tracked = items[item].tracked;

  const evidence = (r) => [...r.made, ...r.empty].map(([a, x]) => `<div>${esc(axes[a])}: ${esc(tax.tiers[x.tier].label)}</div>`).join('') || '<span class="muted">Not assessed</span>';
  const table = (list) => `<div class="scroll"><table><thead><tr><th scope="col">Country</th>${tracked ? '<th scope="col" class="n">Open trials</th>' : ''}<th scope="col">Manufacturing evidence</th></tr></thead><tbody>${list.map((r) => `<tr><th scope="row"><button class="link" data-iso="${r.iso3}">${esc(r.name)}</button></th>${tracked ? `<td class="n">${r.trials.toLocaleString('en-GB')}</td>` : ''}<td>${evidence(r)}</td></tr>`).join('')}</tbody></table></div>`;
  const group = (title, text, list) => `<h3>${title}: ${list.length}</h3><p class="muted">${text}</p>${list.length ? table(list) : ''}`;
  const sources = [...new Set(rows.flatMap((r) => r.ids))];

  el.innerHTML = `<div><button id="back">Back</button><h2>${esc(label)}</h2>
    <p><label>Modality <select id="pick">${Object.entries(items).map(([k, v]) => `<option value="${esc(k)}" ${k === item ? 'selected' : ''}>${esc(v.label)}</option>`).join('')}</select></label> <button id="togrid">See all countries and modalities on one grid</button></p>
    <p class="muted">Trials show where products are tested, never where they are made. Trade shows goods crossing a border, not who made them.</p>
    <div id="analysis"><p role="status">Loading…</p></div>
    <h3>Country by country</h3><p class="muted">Research and manufacturing evidence side by side, to show where evidence is missing. Countries are listed by name.</p>
    ${tracked ? `${group('Research and manufacturing evidence', `At least ${least} open trials, and at least one manufacturing record.`, both)}
    ${group('Research, but no manufacturing evidence yet', `At least ${least} open trials and no manufacturing record. This is a gap in this site’s evidence, not a finding about the country.`, missing)}
    ${group('Manufacturing evidence, with little or no research', `A manufacturing record and fewer than ${least} open trials.`, made)}
    ${few ? `<p class="muted">Another ${few} ${few === 1 ? 'country has' : 'countries have'} fewer than ${least} open trials and no manufacturing record.</p>` : ''}`
    : `<p>Trials are not tagged for this modality, so only manufacturing evidence is shown.</p>${group('Manufacturing evidence', 'At least one manufacturing record.', made)}`}
    <p class="cite">${tracked ? `Trials: ClinicalTrials.gov, data as of ${esc(asOf(atlas, ['ctgov']))}. Tags are keyword matches and miss some trials. ` : ''}${sources.length ? `Manufacturing records: data as of ${esc(asOf(atlas, sources))}. Open a country to read them.` : 'No manufacturing record for this modality yet.'}</p></div>`;
  el.querySelector('#back').onclick = onBack;
  el.querySelector('#togrid').onclick = onGrid;
  el.querySelector('#pick').onchange = (e) => onPick(e.target.value);
  const box = el.querySelector('#analysis');
  analysis().then((found) => {
    box.innerHTML = found.items[item] ? answers(atlas, found, item) + sideBySide(atlas, found) : '';
    for (const b of box.querySelectorAll('[data-iso]')) b.onclick = () => atlas.countries[b.dataset.iso] && onCountry(b.dataset.iso);
    for (const b of box.querySelectorAll('[data-modality]')) b.onclick = () => onPick(b.dataset.modality);
  }).catch(() => { box.innerHTML = '<p role="status">The analysis did not load. Check your connection and open the page again.</p>'; });
  for (const b of el.querySelectorAll('[data-iso]')) b.onclick = () => onCountry(b.dataset.iso);
}
