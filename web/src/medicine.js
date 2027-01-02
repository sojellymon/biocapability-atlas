// One medicine across countries: the map of where records name a maker of it, and its page. Countries only, never sites.
import { KIND, NOTE, products } from './companies.js';
import { drawPlaces, placesMap } from './flat.js';
import { keyOf, mapsPicture, SAVE, savable } from './picture.js';
import { asOf } from './profile.js';
import { day, esc, reportLink } from './text.js';
import { hover } from './visuals.js';

const STEPS = { commercial_ds: 'Active substance', commercial_dp: 'Finished medicine' };
const FEW = 6; // more companies than this in one country fold away
const LIMITS = 'Most records cover medicines sold in the EU or the US, or checked by WHO. US labels rarely name who makes the active substance, and EMA documents name it only for biologics.';
const sources = (m) => [...new Set(m.made.flatMap((r) => r.makes.map((x) => x.source_id)))];
const count = (n) => `${n} countr${n === 1 ? 'y' : 'ies'}`;
const place = (atlas, k) => `<button class="link" data-iso="${k}">${esc(atlas.countries[k].name)}</button>`;
const where = (m, step) => m.made.filter((r) => r.makes.some((x) => x.axis === step));

export function medicineLayer(atlas, m) {
  const ds = new Set(where(m, 'commercial_ds').map((r) => r.iso3)), dp = new Set(where(m, 'commercial_dp').map((r) => r.iso3));
  const bins = new Map(m.made.map((r) => [atlas.countries[r.iso3], ds.has(r.iso3) && dp.has(r.iso3) ? 2 : ds.has(r.iso3) ? 1 : 0]));
  const words = ['Finished medicine only', 'Active substance only', 'Active substance and finished medicine'];
  const list = (b) => m.made.filter((r) => bins.get(atlas.countries[r.iso3]) === b);
  const shown = [2, 1, 0].filter((b) => list(b).length);
  return {
    theme: 'medicine', label: esc(m.name), asOf: asOf(atlas, sources(m)),
    bin: (c) => bins.get(c) ?? -1, text: (c) => (bins.has(c) ? `Makers on record: ${words[bins.get(c)].toLowerCase()}` : `No maker of ${esc(m.name)} on record here`),
    legend: [...shown.map((b) => [b, `${words[b]} (${count(list(b).length)})`]), [-1, 'No maker on record here']],
    places: `<p class="places">${m.made.map((r, i) => `<span>${place(atlas, r.iso3)}${i < m.made.length - 1 ? ',' : ''}</span>`).join(' ')}</p>`,
    note: `Shows where records name a company as a maker of this medicine. ${LIMITS} A country without a colour can still make it. ${NOTE}`,
  };
}

function table(atlas, m, step) {
  const held = where(m, step);
  if (!held.length) return `<p class="muted">No maker on record. ${step === 'commercial_ds' ? 'Few sources name who makes an active substance.' : 'For biologics, the EMA documents we read name only the active substance’s makers.'} That is a gap in the sources, not a finding.</p>`;
  const firm = (x) => `<div><button class="link" data-firm="${esc(x.company)}">${esc(x.company)}</button>: ${products(x)} <span class="muted">${KIND[x.evidence_class]}</span></div>`;
  const row = (r) => {
    const makes = r.makes.filter((x) => x.axis === step), all = makes.map(firm).join(''), n = new Set(makes.map((x) => x.company)).size;
    return `<tr><th scope="row">${place(atlas, r.iso3)}</th><td>${n > FEW ? `<details><summary>${n} companies, A to Z</summary>${all}</details>` : all}</td></tr>`;
  };
  return `<div class="scroll"><table class="makers"><thead><tr><th scope="col">Country</th><th scope="col">Companies named, and the products</th></tr></thead><tbody>${held.map(row).join('')}</tbody></table></div>`;
}

// How many EU products rest on one country. The documents name every maker authorised for the EU product.
function eu(atlas, x) {
  if (!x) return '';
  const many = x.products > 1;
  const first = many ? `EMA documents name the makers for ${x.products} EU-authorised products: ${count(x.countries)} in all. For ${x.single || 'none'} of the products, every maker named is in one country.`
    : `EMA documents name the makers for 1 EU-authorised product, in ${count(x.countries)}.`;
  return `<p>${first}${x.biosimilars ? ` ${x.biosimilars} ${x.biosimilars === 1 ? 'is a biosimilar' : 'are biosimilars'}.` : ''} Other markets can have other makers. <span class="cite">${['ema_sites', 'ema_medicines'].map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>`).join('; ')}, data as of ${esc(asOf(atlas, ['ema_sites', 'ema_medicines']))}</span></p>`;
}

// Shortages that regulators report. Each list covers its own market, and nothing here bears on where a medicine is made.
const MARKETS = { fda_shortages: 'United States', ema_shortages: 'EU and EEA' };
function shortages(atlas, m) {
  const lists = (atlas.shortage_lists ?? []).filter((id) => MARKETS[id] && atlas.sources[id]);
  if (!lists.length) return '';
  const held = m.shortages ?? [];
  const row = (x) => `<tr><th scope="row">${MARKETS[x.source_id]}</th><td><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.name)}</a>${x.packs ? `<div class="muted">${x.out || 'None'} of ${x.packs} pack${x.packs === 1 ? '' : 's'} listed as unavailable</div>` : ''}</td><td>${x.since ? esc(day(x.since)) : '<span class="muted">Not stated</span>'}</td><td>${esc(day(x.updated))}</td></tr>`;
  const none = lists.filter((id) => !held.some((x) => x.source_id === id));
  return `<section><h3>Reported shortages</h3>${held.length ? `<div class="scroll"><table><thead><tr><th scope="col">Market</th><th scope="col">Listed as</th><th scope="col">First posted</th><th scope="col">Last updated</th></tr></thead><tbody>${held.map(row).join('')}</tbody></table></div>` : ''}
    ${none.length ? `<p>No current shortage listed for ${none.map((id) => `the ${MARKETS[id]}`).join(' or ')}.</p>` : ''}
    <p class="muted">Read once a month, so open the list for today’s position. Each list covers its own market, and other countries have their own.${lists.includes('ema_shortages') ? ' The European list holds only shortages handled at EU level; each member country also keeps its own.' : ''} Not medical advice.</p>
    <p class="cite">${lists.map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>, data as of ${esc(day(atlas.sources[id].data_as_of))}`).join('; ')}</p></section>`;
}

export function renderMedicine(el, atlas, m, { shapes, onBack, onMap, onCountry }) {
  const layer = medicineLayer(atlas, m);
  const kinds = m.items.map((k) => atlas.taxonomy.modalities[k].label).join('; ');
  const names = [m.also.length ? `Also called ${esc(m.also.join(', '))}.` : '', m.brands.length ? `EU brand names include ${esc(m.brands.slice(0, 12).join(', '))}${m.brands.length > 12 ? ` and ${m.brands.length - 12} more` : ''}.` : ''].filter(Boolean).join(' ');
  const part = (step) => { const n = where(m, step).length; return n ? count(n) : 'no country'; };
  el.innerHTML = `<div><button id="back">Back</button><h2>${esc(m.name)}</h2>
    <p class="headline">Records name makers of the active substance in ${part('commercial_ds')}, and of the finished medicine in ${part('commercial_dp')}.</p>
    ${names ? `<p>${names}</p>` : ''}<p class="muted">Counted under: ${esc(kinds)}.</p>
    <p>${m.made.length === 1 ? 'One country on record does not mean this medicine is made only there. ' : ''}${LIMITS} ${NOTE}</p>
    ${placesMap(layer)}${SAVE.replace('<button', `${onMap ? '<button id="onmap">Show on the globe</button> ' : ''}<button`)}
    ${Object.entries(STEPS).map(([step, label]) => `<section><h3>${label}</h3>${step === 'commercial_ds' ? eu(atlas, m.eu) : ''}${table(atlas, m, step)}</section>`).join('')}
    ${shortages(atlas, m)}
    <h3>Sources</h3><p class="cite">${sources(m).map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>, data as of ${esc(asOf(atlas, [id]))}`).join('; ')}</p>
    <p class="muted">Salts, strengths and forms of one medicine are grouped by name, so a tablet and an injection can share a page. Names are matched by spelling, and a few may be missed. Where a medicine is made does not show where it is approved or available. Not medical advice.</p>
    <p class="muted">Something wrong or missing? ${reportLink(m.name, [], 'Tell us on GitHub')}. Reports are public and need a free account.</p></div>`;
  el.querySelector('#back').onclick = onBack;
  hover(el.firstElementChild);
  drawPlaces(el, atlas, shapes, layer, onCountry);
  savable(el, atlas, m.name, () => ({
    title: `Countries where public records name a maker of ${m.name}`, key: keyOf(el.querySelector('.flatkey')), note: 'A missing record can be a gap in the atlas. Where a medicine is made does not show where it is approved or available.',
    source: `${(sources(m)).map((id) => atlas.sources[id].name).join('; ')}, data as of ${asOf(atlas, sources(m))}.`, ...mapsPicture([el.querySelector('.flat')], 1),
  }));
  if (onMap) el.querySelector('#onmap').onclick = onMap;
  for (const b of el.querySelectorAll('[data-iso]')) b.onclick = () => onCountry(b.dataset.iso);
}
