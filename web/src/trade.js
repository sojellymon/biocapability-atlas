// Imports and exports of the chosen country. Trade shows goods crossing a border, never where they were made,
// so it has no tier, no colour on the map and no order of countries.
import { esc } from './text.js';

export const WAYS = { imports: 'Imports', exports: 'Exports' };
const CAUTION = 'Trade shows goods crossing a border. It does not show where they were made.';
const n = (x) => x.toLocaleString('en-GB');
const pc = (x) => (x >= 0.01 ? `${Math.round(100 * x)}%` : 'under 1%');
const few = (x, d = 1) => x.toLocaleString('en-GB', { maximumFractionDigits: x < 10 ? d : 0 });
// From thousands of dollars.
export const money = (v) => (v >= 999500 ? `$${few(v / 1e6)} billion` : v >= 999.5 ? `$${few(v / 1e3)} million` : v >= 1 ? `$${n(Math.round(v) * 1000)}` : 'under $1,000');
const weight = (t) => (t == null ? 'Not known' : t < 1 ? 'under 1' : n(Math.round(t)));

export const place = (atlas, k) => atlas.countries[k]?.name ?? atlas.trade.other_places[k] ?? k;
const source = (atlas) => `<span class="cite"><a href="${esc(atlas.sources.baci.url)}" target="_blank" rel="noopener">${esc(atlas.sources.baci.name)}</a>, data as of ${esc(atlas.sources.baci.data_as_of)}. A yearly estimate that reconciles what both countries report, so official figures can differ.</span>`;

// The latest year for one product group and direction, or nothing.
export function flow(atlas, c, group, way) {
  const f = c.trade?.[group]?.[way], total = f?.years[atlas.trade.years.at(-1)];
  return total && { ...f, ...total };
}
const share = (f, p) => p.value / f.value;

function sentence(atlas, c, way) {
  const f = flow(atlas, c, 'all', way), year = atlas.trade.years.at(-1);
  if (!f) return `<p><strong>${WAYS[way]}:</strong> none recorded in ${year}.</p>`;
  const top = f.partners.slice(0, 3).map((p) => `${place(atlas, p.iso3)} (${pc(share(f, p))})`);
  return `<p><strong>${WAYS[way]}:</strong> ${money(f.value)} in ${year}. Largest ${way === 'imports' ? 'supplier' : 'buyer'}${top.length > 1 ? 's' : ''}: ${esc(new Intl.ListFormat('en-GB').format(top))}. <button class="link" data-trade="${way}">See ${way}</button></p>`;
}

// How far each product group rests on its largest supplier. For the chosen country only: nothing here orders countries.
const name = (atlas, g) => atlas.taxonomy.trade_groups[g].label.replace(/^(Human|Packaged|Unpackaged|Antibodies|Antibiotics|Blood|Cell)/, (w) => w.toLowerCase());
const passing = (atlas, k) => `${place(atlas, k)} also imports a lot in this group, so some of this may have been made elsewhere.`;
const held = (atlas, c) => Object.keys(atlas.taxonomy.trade_groups).filter((g) => c.reliance?.[g]).map((g) => ({ g, ...c.reliance[g] }));

export function relianceLine(atlas, c) {
  const rows = held(atlas, c).filter((r) => r.g !== 'all'), half = rows.filter((r) => r.share >= atlas.taxonomy.profile_rules.reliance_half).sort((a, b) => b.share - a.share);
  if (!rows.length) return '';
  const list = new Intl.ListFormat('en-GB').format(half.slice(0, 3).map((r) => `${name(atlas, r.g)} (${place(atlas, r.supplier)}, ${pc(r.share)})`));
  return `<p><strong>Reliance on one supplier:</strong> ${half.length ? `one country supplies at least half of imports in ${half.length} of ${rows.length} product groups${half.length > 3 ? ', most of all' : ':'} ${esc(list)}.` : `no single country supplies half of imports in any of ${rows.length} product groups.`}</p>`;
}

function relianceTable(atlas, c) {
  const rows = held(atlas, c);
  if (!rows.length) return '';
  const least = money(atlas.taxonomy.profile_rules.reliance_imports);
  return `<div class="scroll"><table class="traded"><thead><tr><th scope="col">Group</th><th scope="col">Largest supplier</th><th scope="col" class="n">Its share</th><th scope="col" class="n">Largest three</th><th scope="col" class="n">Suppliers</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row">${esc(atlas.taxonomy.trade_groups[r.g].label)}</th><td>${esc(place(atlas, r.supplier))}${r.passes ? '<div class="muted">May pass on goods made elsewhere</div>' : ''}</td><td class="n">${pc(r.share)}</td><td class="n">${pc(r.three)}</td><td class="n">${n(r.suppliers)}</td></tr>`).join('')}</tbody></table></div>
    <p class="muted">Share of import value in ${atlas.trade.years.at(-1)}. Groups with less than ${least} of imports are left out. “May pass on” means the supplier’s own imports in the group are at least half its exports. A large share is one year’s pattern, not a measure of risk, and it says nothing about what the country makes for itself.</p>`;
}

// The other way round: who takes at least half of a product group's imports from the chosen country. A to Z, never by size.
const leant = (atlas, c) => Object.keys(atlas.taxonomy.trade_groups).filter((g) => c.dependents?.[g]).map((g) => ({ g, ...c.dependents[g] }));
function dependentsLine(atlas, c) {
  if (!c.trade) return '';
  const rows = leant(atlas, c).filter((r) => r.g !== 'all');
  const list = new Intl.ListFormat('en-GB').format(rows.map((r) => `${name(atlas, r.g)} (${r.on.length} of ${r.of} importers)`));
  return `<p><strong>Who depends on it:</strong> ${rows.length ? `it supplies at least half of another country’s imports of ${esc(list)}.` : 'no country takes half of its imports in any product group from here.'}</p>`;
}
function dependentsTable(atlas, c) {
  const rows = leant(atlas, c);
  if (!rows.length) return '';
  const one = ([k, s]) => `<span><button class="link" data-iso="${esc(k)}">${esc(place(atlas, k))}</button> (${pc(s)})</span>`;
  return `<div class="scroll"><table class="leant"><thead><tr><th scope="col">Group</th><th scope="col">Countries that take at least half of these imports from ${esc(c.name)}, A to Z</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row">${esc(atlas.taxonomy.trade_groups[r.g].label)}${r.passes ? '<div class="muted">May pass on goods made elsewhere</div>' : ''}</th><td>${r.on.map(one).join(', ')}<div class="muted">${r.on.length} of ${r.of} importing countries</div></td></tr>`).join('')}</tbody></table></div>
    <p class="muted">The figure is ${esc(c.name)}’s share of that country’s import value in ${atlas.trade.years.at(-1)}. Countries importing less than ${money(atlas.taxonomy.profile_rules.reliance_imports)} in a group are left out. Goods sent on from ${esc(c.name)} may have been made elsewhere. What a country makes for itself is not counted.</p>`;
}

// Rows for the comparison of chosen countries. Each cell stands on its own: no total across countries and no order.
export function tradeRows(atlas, all) {
  const none = (c) => `<span class="muted">${c.trade ? 'None recorded' : 'No trade data'}</span>`;
  const top = (c, way) => { const f = flow(atlas, c, 'all', way); return f ? esc(new Intl.ListFormat('en-GB').format(f.partners.slice(0, 3).map((p) => `${place(atlas, p.iso3)} (${pc(share(f, p))})`))) : none(c); };
  const total = (c, way) => { const f = flow(atlas, c, 'all', way); return f ? money(f.value) : none(c); };
  const balance = (c) => { const [i, e] = ['imports', 'exports'].map((w) => flow(atlas, c, 'all', w)?.value ?? 0); return i ? (e >= 2 * i ? `${few(e / i)} times` : pc(e / i)) : none(c); };
  const groups = Object.entries(atlas.taxonomy.trade_groups).filter(([g]) => g !== 'all' && all.some((c) => c.reliance?.[g]));
  return [
    ['Imports', ...all.map((c) => total(c, 'imports'))], ['Exports', ...all.map((c) => total(c, 'exports'))],
    ['Exports against imports', ...all.map(balance)],
    ['Largest suppliers', ...all.map((c) => top(c, 'imports'))], ['Largest buyers', ...all.map((c) => top(c, 'exports'))],
    ...groups.map(([g, x]) => [`Largest supplier: ${esc(x.label)}`, ...all.map((c) => { const r = c.reliance?.[g]; return r ? `${esc(place(atlas, r.supplier))}, ${pc(r.share)}${r.passes ? '<br><span class="muted">May pass on goods made elsewhere</span>' : ''}` : '<span class="muted">Too little to say</span>'; })]),
  ];
}

// The short section on the summary card.
export function tradeCard(atlas, c) {
  if (!atlas.trade) return '';
  return `<section class="trade"><h3>What crosses the border?</h3>${c.trade ? `${sentence(atlas, c, 'imports')}${sentence(atlas, c, 'exports')}${relianceLine(atlas, c)}${dependentsLine(atlas, c)}<p>${CAUTION}</p>${source(atlas)}` : '<p>No trade data in this source. That is a gap in the data, not a finding of no trade.</p>'}</section>`;
}

// Named partners, everyone else together, and the total. The table view and the sidebar share it.
export function partnerTable(atlas, c, group, way) {
  const f = flow(atlas, c, group, way);
  if (!f) return `<p>${c.trade ? `No ${way} recorded in this group in ${atlas.trade.years.at(-1)}.` : 'No trade data in this source.'}</p>`;
  const rest = f.partner_count - f.partners.length, left = Math.max(0, f.value - f.partners.reduce((a, p) => a + p.value, 0));
  const row = (name, v, t, s) => `<tr><th scope="row">${name}</th><td class="n">${money(v)}</td><td class="n">${s}</td><td class="n">${t}</td></tr>`;
  return `<div class="scroll"><table class="partners"><thead><tr><th scope="col">${way === 'imports' ? 'From' : 'To'}</th><th scope="col" class="n">Value</th><th scope="col" class="n">Share</th><th scope="col" class="n">Tonnes</th></tr></thead><tbody>
    ${f.partners.map((p) => row(atlas.countries[p.iso3] ? `<button class="link" data-iso="${esc(p.iso3)}">${esc(place(atlas, p.iso3))}</button>` : esc(place(atlas, p.iso3)), p.value, weight(p.tonnes), pc(share(f, p)))).join('')}
    ${rest > 0 ? row(`${n(rest)} other${rest === 1 ? '' : 's'}`, left, '', pc(left / f.value)) : ''}
    ${row('Total', f.value, weight(f.tonnes), '')}</tbody></table></div>`;
}

// One bar a year, each with its figure. Bars start at nothing and share one scale within the chart.
const yearly = (atlas, f) => {
  const top = Math.max(...atlas.trade.years.map((y) => f.years[y]?.value ?? 0));
  return `<p><strong>Value by year</strong></p>${atlas.trade.years.map((y) => `<div class="bar money"><span>${y}</span>${f.years[y] ? `<b style="width:${(100 * f.years[y].value) / top}%"></b><span>${money(f.years[y].value)}</span>` : '<i></i><span>None recorded</span>'}</div>`).join('')}`;
};

// The sidebar when Trade is chosen under Show.
export function tradeDetail(atlas, c, layer) {
  const groups = atlas.taxonomy.trade_groups, [, group, way] = layer.id.split('/'), other = way === 'imports' ? 'exports' : 'imports';
  if (!c.trade) return '<p class="headline">No trade data in this source</p><p>BACI has no figures for this place. That is a gap in the data, not a finding of no trade.</p>';
  const f = flow(atlas, c, group, way), back = flow(atlas, c, group, other);
  const rest = Object.keys(groups).filter((g) => g !== group && flow(atlas, c, g, way));
  return `<p class="headline">${f ? `${money(f.value)} in ${atlas.trade.years.at(-1)}` : `None recorded in ${atlas.trade.years.at(-1)}`}</p>
    <p>${CAUTION}${way === 'exports' ? ' Exports can include goods made elsewhere and passed through.' : ' Imports do not show that patients can get a medicine.'}</p>
    ${way === 'imports' && c.reliance?.[group] ? `<p>${esc(place(atlas, c.reliance[group].supplier))} supplied ${pc(c.reliance[group].share)} by value, and the three largest suppliers ${pc(c.reliance[group].three)}.${c.reliance[group].passes ? ` ${esc(passing(atlas, c.reliance[group].supplier))}` : ''}</p>` : ''}
    ${partnerTable(atlas, c, group, way)}
    ${c.trade[group]?.[way] ? yearly(atlas, c.trade[group][way]) : ''}
    <p class="muted">${esc(groups[group].note)} Values are in US dollars, not adjusted for inflation. Tonnes are not doses.</p>
    ${source(atlas)}
    <h3>Alongside</h3><ul class="picks"><li><button class="link" data-axis="${other}">${WAYS[other]} in this group</button> <span>${back ? money(back.value) : 'None recorded'}</span></li></ul>
    ${rest.length ? `<h3>Other product groups</h3><ul class="picks">${rest.map((g) => `<li><button class="link" data-pick="trade/${esc(g)}">${esc(groups[g].label)}</button> <span>${money(flow(atlas, c, g, way).value)}</span></li>`).join('')}</ul>` : ''}`;
}

// The section of the full profile.
export function tradeProfile(atlas, c) {
  if (!atlas.trade) return '';
  const groups = atlas.taxonomy.trade_groups, year = atlas.trade.years.at(-1);
  const cell = (g, way) => { const f = flow(atlas, c, g, way); return `<td class="n">${f ? money(f.value) : '<span class="muted">None recorded</span>'}</td>`; };
  const traded = Object.entries(groups).filter(([g]) => c.trade?.[g]);
  const fold = (title, inner) => `<details><summary>${title}</summary>${inner}</details>`;
  return `<section><h3>What crosses the border?</h3>${!c.trade ? '<p>No trade data in this source. That is a gap in the data, not a finding of no trade.</p>' : `${sentence(atlas, c, 'imports')}${sentence(atlas, c, 'exports')}${relianceLine(atlas, c)}${dependentsLine(atlas, c)}<p>${CAUTION} Exports can include goods made elsewhere and passed through.</p>${source(atlas)}
    ${fold(`Product groups, ${year}`, `<div class="scroll"><table class="traded"><thead><tr><th scope="col">Group</th><th scope="col" class="n">Imports</th><th scope="col" class="n">Exports</th></tr></thead><tbody>${traded.map(([g, x]) => `<tr><th scope="row">${esc(x.label)}<div class="muted">${esc(x.note)}</div></th>${cell(g, 'imports')}${cell(g, 'exports')}</tr>`).join('')}</tbody></table></div>`)}
    ${held(atlas, c).length ? fold('How far imports rest on one supplier', relianceTable(atlas, c)) : ''}
    ${leant(atlas, c).length ? fold('Which countries depend on it', dependentsTable(atlas, c)) : ''}
    ${Object.keys(WAYS).map((way) => (flow(atlas, c, 'all', way) ? fold(`${WAYS[way]} by partner, all pharmaceutical products`, `${partnerTable(atlas, c, 'all', way)}${yearly(atlas, c.trade.all[way])}<p class="muted">US dollars, not adjusted for inflation. Tonnes are not doses.</p>`) : '')).join('')}`}</section>`;
}

// Great-circle lines between the chosen country and its named partners, in the direction the goods move.
const rad = Math.PI / 180;
function arc(a, b) {
  const v = ([x, y]) => [Math.cos(y * rad) * Math.cos(x * rad), Math.cos(y * rad) * Math.sin(x * rad), Math.sin(y * rad)];
  const p = v(a), q = v(b), w = Math.acos(Math.min(1, Math.max(-1, p[0] * q[0] + p[1] * q[1] + p[2] * q[2])));
  if (w < 1e-6) return [a, b];
  const out = [], steps = Math.max(8, Math.ceil(w / rad / 2));
  for (let i = 0; i <= steps; i++) {
    const s = Math.sin((1 - i / steps) * w) / Math.sin(w), t = Math.sin((i / steps) * w) / Math.sin(w);
    const [x, y, z] = p.map((e, j) => s * e + t * q[j]);
    let lon = Math.atan2(y, x) / rad;
    const last = out.at(-1)?.[0];
    while (last !== undefined && lon - last > 180) lon -= 360; // no jump where the map's edges meet
    while (last !== undefined && last - lon > 180) lon += 360;
    out.push([lon, Math.atan2(z, Math.hypot(x, y)) / rad]);
  }
  return out;
}
export const WIDTHS = [[0.2, 6, '20% or more of the total'], [0.05, 3.2, '5% to 20%'], [0, 1.4, 'Under 5%']];
export function lines(atlas, c, iso3, layer, centre) {
  const [, group, way] = layer.id.split('/'), f = flow(atlas, c, group, way), here = centre(iso3);
  const drawnTo = !f || !here ? [] : f.partners.map((p) => [p, centre(p.iso3)]).filter(([, at]) => at);
  return { type: 'FeatureCollection', features: drawnTo.flatMap(([p, at]) => {
    const path = way === 'imports' ? arc(at, here) : arc(here, at), last = path.length - 1;
    const width = WIDTHS.find(([least]) => share(f, p) >= least)[1];
    // Arrowheads sit towards the partner, where lines are furthest apart, but near enough to stay in sight on a long line.
    const away = Math.min(Math.round(last * 0.7), 15), at0 = way === 'imports' ? last - away : away, reach = Math.min(at0, last - at0);
    return [['line', path], ['head', path.slice(at0 - reach, at0 + reach + 1)]]
      .map(([kind, coordinates]) => ({ type: 'Feature', properties: { kind, width }, geometry: { type: 'LineString', coordinates } }));
  }) };
}
// What the pointer reads out over a partner.
export function tip(atlas, c, layer, iso3) {
  const [, group, way] = layer.id.split('/'), f = c && flow(atlas, c, group, way), p = f?.partners.find((x) => x.iso3 === iso3);
  return p ? `${pc(share(f, p))} of ${esc(c.name)}’s ${way} in this group: ${money(p.value)}` : '';
}
