import '@fontsource/inria-serif/400.css';
import '@fontsource/inria-serif/400-italic.css';
import '@fontsource/inria-serif/700.css';
import '@fontsource/inria-serif/700-italic.css';
import 'maplibre-gl/dist/maplibre-gl.css';
import './style.css';
import { Map as GlobeMap, NavigationControl, setWorkerUrl } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { renderCharts } from './charts.js';
import { addCite } from './cite.js';
import { MOST, renderCompare } from './compare.js';
import { contents } from './contents.js';
import { fileName, filteredRows, narrowKey, narrowNote, OUTSIDE, renderUse, save, toCsv } from './filtered.js';
import { firmLayer, renderFirm } from './firm.js';
import { renderGrid } from './grid.js';
import { colour, GLOBE, makeLayers, PAPER, SPOT } from './layers.js';
import { medicineLayer, renderMedicine } from './medicine.js';
import { renderMethods } from './methods.js';
import { renderModality } from './modality.js';
import { renderPanel } from './panel.js';
import { asOf, renderProfile } from './profile.js';
import { attach, makeSearch, shelf } from './search.js';
import { day, DOWNLOAD, esc } from './text.js';
import { lines, partnerTable, tip as tradeTip } from './trade.js';
import { renderWelcome } from './welcome.js';

setWorkerUrl(workerUrl);
const $ = (id) => document.getElementById(id);
const load = async (f) => {
  const r = await fetch(`${import.meta.env.BASE_URL}data/${f}?v=${__DATA_VERSION__[f.split('/')[0]]}`);
  if (!r.ok) throw new Error(`${f}: ${r.status}`);
  return r.json();
};

const [atlas, shapes] = await Promise.all([load('atlas.json'), load('shapes.json')]).catch((e) => {
  $('loading').innerHTML = 'The atlas did not load. Check your connection. <button>Try again</button>';
  $('loading').querySelector('button').onclick = () => location.reload();
  throw e;
});
$('loading').remove();
// Records and full answers load country by country, when a reader opens one. They are merged into `atlas.countries`.
const loading = {}, whole = new Set();
const detail = (iso3) => (loading[iso3] ??= load(`country/${iso3}.json`)
  .then((c) => { Object.assign(atlas.countries[iso3], c); whole.add(iso3); })
  .catch((e) => { delete loading[iso3]; throw e; }));
const latest = new Map(); // the last thing asked of each element, so a slow answer never replaces a newer one
function withDetail(el, iso3s, render) {
  latest.set(el, render);
  if (iso3s.every((k) => whole.has(k))) return render();
  const say = (html) => { el.innerHTML = `<div><h2>${esc(iso3s.map((k) => atlas.countries[k].name).join(', '))}</h2><p role="status">${html}</p><p class="actions"><button data-shut>Close</button></p></div>`; el.hidden = false; el.querySelector('[data-shut]').onclick = () => (el === $('panel') ? close() : leave()); };
  say('Loading…');
  Promise.all(iso3s.map(detail)).then(() => latest.get(el) === render && !el.hidden && render(), () => {
    if (latest.get(el) !== render || el.hidden) return;
    say('This country’s data did not load. Check your connection. <button data-again>Try again</button>');
    el.querySelector('[data-again]').onclick = () => withDetail(el, iso3s, render);
  });
}
const layers = makeLayers(atlas);
const list = Object.entries(atlas.countries).sort((a, b) => a[1].name.localeCompare(b[1].name));
const search = makeSearch(atlas, { rules: () => load('index/topics.json'), companies: () => load('index/companies.json'), medicines: () => load('index/medicines.json') });
// Links look like #country=EGY&layer=trials&view=table. The older #EGY still works.
const read = () => {
  const hash = location.hash.slice(1);
  return new URLSearchParams(hash.includes('=') ? hash : { country: hash });
};
let layer = layers[0];
let map = null;
let selected = null;
let page = ''; // the reading page on show: profile, compare, modality, methods or none
let modality = ''; // the one on the modality page, or none for the maps of all of them
let charts = { off: '', line: '' }; // the countries picked on the charts page
let others = []; // countries compared with the selected one
if (matchMedia('(max-width: 720px)').matches) $('search').placeholder = 'Search the atlas'; // the full prompt does not fit
let drawn = false; // the globe accepts changes only once it has loaded

// Three menus: what to show, then for which modality or area, then at which stage. The last two hide when unused.
const options = (items, value) => items.map(([v, t]) => `<option value="${v}" ${v === value ? 'selected' : ''}>${esc(t)}</option>`).join('');
function menus() {
  const mine = layers.filter((l) => l.theme === layer.theme && l.ready);
  const items = [...new Map(mine.filter((l) => l.item).map((l) => [l.item, l])).values()];
  const groups = [...new Set(items.map((l) => l.group))];
  const axes = mine.filter((l) => l.item === layer.item && l.axis);
  const list = (g) => options(items.filter((l) => l.group === g).map((l) => [l.item, l.itemLabel]), layer.item);
  const themes = Object.entries(GLOBE).filter(([t]) => layers.some((l) => l.theme === t && l.ready));
  $('theme').innerHTML = firm ? `<option selected disabled>${KINDS[firm.kind]}</option>${options(themes)}` : options(themes, layer.theme);
  $('item').innerHTML = groups.map((g) => (g ? `<optgroup label="${g}">${list(g)}</optgroup>` : list(g))).join('');
  $('axis').innerHTML = options(axes.map((l) => [l.axis, l.axisLabel]), layer.axis);
  $('item').parentElement.hidden = Boolean(firm) || !items.length;
  $('axisname').textContent = layer.years ? 'Year' : { treatment: 'Question', trade: 'Direction' }[layer.theme] ?? 'Stage';
  $('axis').parentElement.hidden = Boolean(firm) || axes.length < 2;
}

// Keeps the modality, area or stage where the new choice also has it.
function choose(theme, item, axis) {
  const mine = layers.filter((l) => l.theme === theme && l.ready);
  const same = mine.filter((l) => l.item === item);
  const reframe = selected && (theme === 'trade') !== (layer.theme === 'trade');
  // A new theme opens on its fullest map, not on whichever comes first.
  firm = asking = null;
  layer = same.find((l) => l.axis === axis) ?? same[0] ?? mine.reduce((a, b) => ((b.reach ?? 0) > (a.reach ?? 0) ? b : a));
  $('miss').textContent = '';
  welcome(false);
  menus();
  draw();
  if (selected) sidebar();
  else if (narrow.matches) frame();
  if (reframe) turnTo(selected);
  share();
}
// A country opens its card. A product or disease shows its map, with the manufacturing or treatment evidence for it.
// A company colours the countries where records name it as a maker, and has a page with the detail.
// A medicine works the same way: the countries where records name a maker of it.
const KINDS = { company: 'Company', medicine: 'Medicine' }; // each is also a folder of files, a page and a word in the address
let firm = null; // the company or medicine on show: its kind and name, the countries, and what the records say
let asking = null; // one still loading, and whether its page was asked for
// `restoring` is an address being followed: what else it asks for stays open.
async function company(name, asPage, restoring = false, kind = 'company') {
  const mine = asking = { kind, name, asPage };
  let held;
  try { held = (await load(`${kind}/${shelf(name)}.json`))[name]; } catch { held = null; }
  if (asking !== mine) return;
  asking = null;
  mine.asPage ||= !map;
  if (!held) { $('miss').textContent = `The records for ${name} did not load, or are no longer held.`; return share(); }
  welcome(false);
  if (!mine.asPage && !restoring) { if (page) showPage(''); if (selected) close(); }
  firm = kind === 'medicine' ? { kind, name, ...held } : { kind, name, held };
  const places = firm.places = (held.made ?? held).map((r) => r.iso3);
  menus();
  draw();
  if (mine.asPage) showPage(kind);
  else if (!restoring) {
    if (!$('table').hidden) showTable(false);
    frame();
    face(places);
  } else if (!selected) face(places);
  share();
}
function dropCompany() {
  asking = firm = null;
  menus();
  draw();
  share();
  $('theme').focus();
}
function showTopic({ id: item, label, kind }) {
  if (page) showPage('');
  const made = kind === 'product';
  const ways = layers.filter((l) => l.item === item && l.ready && l.theme !== 'trials');
  const best = made ? ways[0] : ways.reduce((a, b) => (b.reach > (a?.reach ?? -1) ? b : a), null);
  if (best) choose(best.theme, item, best.axis);
  else choose('trials', item);
  $('miss').textContent = `Showing ${best ? `${made ? 'manufacturing' : 'treatment'} evidence` : 'trials'}: ${label}.`;
}
// A region opens the table of its countries. From there they can go on the globe.
function area(name) {
  for (const id of Object.keys(FILTERS)) $(id).value = '';
  $('region').value = name;
  narrowed = false;
  if (selected) close();
  go('table');
  fillTable();
  share();
}
attach($('search'), { search,
  onPick: (e) => { $('miss').textContent = ''; if (e.kind === 'country') select(e.id); else if (e.kind === 'region') area(e.id); else if (KINDS[e.kind]) company(e.id, !$('table').hidden, false, e.kind); else showTopic(e); },
  onMiss: (typed) => { $('miss').textContent = search.note(typed) || `Nothing matches “${typed}”. Try a country, a region, a medicine, a type of product such as mAbs, a disease or a company.`; },
});
$('search').addEventListener('input', () => { $('miss').textContent = ''; });
$('asof').textContent = `Each layer and source shows its own date. Site built ${day(atlas.built_at.slice(0, 10))}.`;

function bounds(iso3) {
  const f = shapes.features.find((x) => x.properties.iso3 === iso3);
  if (!f) return null;
  // Largest polygon only, so overseas territories do not drag the view away.
  const polys = f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates;
  let best = null;
  for (const p of polys) {
    const x = p[0].map((q) => q[0]), y = p[0].map((q) => q[1]);
    const b = [Math.min(...x), Math.min(...y), Math.max(...x), Math.max(...y)];
    const area = (b[2] - b[0]) * (b[3] - b[1]);
    if (!best || area > best.area) best = { b, area };
  }
  return best.b;
}

// The address always describes what is on show, so any view can be linked to and the browser's Back button works.
function address() {
  const p = new URLSearchParams();
  const table = !$('table').hidden;
  if (selected) p.set('country', selected);
  const named = asking ?? firm;
  if (named) p.set(named.kind, named.name);
  if (layer !== layers[0]) p.set('layer', layer.id);
  if (view() && (map || view() !== 'table')) p.set('view', view());
  if (page === 'modality' && modality) p.set('modality', modality);
  if (page === 'compare' && selected && others.length) p.set('with', others.join());
  if (page === 'charts') for (const [k, v] of Object.entries(charts)) if (v) p.set(k, v);
  if (table || narrowed || page === 'grid') for (const id of Object.keys(FILTERS)) if ($(id).value && (id !== 'least' || $('makes').value)) p.set(id, $(id).value);
  if (narrowed) p.set('only', '1');
  if (table) {
    if (!$('known').checked) p.set('known', '0');
    if (sort.by !== 'name' || sort.down) p.set('sort', `${sort.down ? '-' : ''}${sort.by}`);
  }
  return `${location.pathname}${location.search}${p.size ? `#${p}` : ''}`;
}

const NAMES = { table: 'Table', compare: 'Compare countries', modality: 'Modalities', charts: 'Charts', grid: 'Manufacturing grid', methods: 'Methods and sources' };
const view = () => page || (asking?.asPage ? asking.kind : '') || ($('table').hidden ? '' : 'table');
let shown = null; // the country and view last written to the address
let depth = 0; // steps taken since arriving
function write() {
  const now = `${selected ?? ''}|${view()}|${(asking ?? firm)?.kind ?? ''}${(asking ?? firm)?.name ?? ''}|${page === 'modality' ? modality : ''}`;
  const at = history.state?.depth ?? 0;
  // A new country or view is a step to go back from. Menus, filters and sorting only update the address.
  const step = shown !== null && now !== shown;
  depth = step ? at + 1 : at;
  history[step ? 'pushState' : 'replaceState']({ depth }, '', address());
  shown = now;
  const about = [view() === 'modality' && modality ? atlas.taxonomy.modalities[modality].label : null, KINDS[view()] || (firm && !view() && !selected) ? (asking ?? firm)?.name : null, selected && ['', 'profile', 'table'].includes(view()) ? atlas.countries[selected].name : null, NAMES[view()]].filter(Boolean);
  document.title = [...about, 'BioCapability Atlas'].join(' · ');
  for (const x of document.querySelectorAll('nav [data-view]')) {
    if (x.dataset.view === (view() === 'grid' ? 'table' : view())) x.setAttribute('aria-current', 'page');
    else x.removeAttribute('aria-current');
  }
  document.body.classList.toggle('reading', Boolean(page));
}
// One action can change several things, so the address is written once, when it has finished.
let queued = false;
function share() {
  if (queued) return;
  queued = true;
  queueMicrotask(() => { queued = false; write(); });
}

// Where the keyboard was before a card or page opened, so closing it returns there.
const from = { panel: null, page: null };
function mark() {
  const e = document.activeElement;
  if (e?.id && e !== $('panel') && e !== $('page')) return `#${e.id}`;
  if (e?.dataset?.iso) return `[data-iso="${e.dataset.iso}"]`;
  return e?.closest('#map') ? '.maplibregl-canvas' : null;
}
function refocus(where) {
  const visible = (e) => e?.getClientRects().length;
  let e = where && document.querySelector(where);
  if (e?.id === 'search' && matchMedia('(pointer: coarse)').matches) e = null; // would open the phone's keyboard
  if (!visible(e)) e = $('panel').hidden ? document.querySelector('nav [aria-current]') ?? $('to-table') : $('panel');
  e.focus({ preventScroll: true });
}

// The sidebar shows the chosen country on the chosen subject.
function sidebar() {
  flows(); // clears the last country's lines while this one loads
  withDetail($('panel'), [selected], () => { flows(); if (layer.theme === 'trade' && !$('table').hidden) fillTable(); renderPanel($('panel'), atlas, selected, layer, {
    onClose: close, onProfile: () => showPage('profile'), onCompare: () => showPage('compare'),
    onItem: (item) => { choose(layers.some((l) => l.theme === layer.theme && l.item === item) ? layer.theme : 'manufacturing', item, layer.axis); $('panel').focus({ preventScroll: true }); },
    onAxis: (axis) => { choose(layer.theme, layer.item, axis); $('panel').focus({ preventScroll: true }); },
    onTrade: seeTrade, onCountry: select,
  }); });
}

// From a trade summary to its lines on the globe, or its table.
function seeTrade(way) {
  if (page) showPage('');
  choose('trade', 'trade/all', way);
  $('panel').focus({ preventScroll: true });
}

const centre = (iso3) => { const b = bounds(iso3); return b && [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; };
const trading = () => !firm && layer.theme === 'trade' && selected && atlas.countries[selected].trade;
function flows() {
  if (!drawn) return;
  map.getSource('flows').setData(trading() ? lines(atlas, atlas.countries[selected], selected, layer, centre) : { type: 'FeatureCollection', features: [] });
}

function select(iso3) {
  if (!selected) { from.panel = mark(); stretch(false); }
  selected = iso3;
  $('miss').textContent = '';
  welcome(false);
  sidebar();
  if (page) showPage(page === 'compare' ? page : 'profile');
  document.body.classList.add('open');
  map?.resize();
  $('panel').focus({ preventScroll: true });
  $('search').value = atlas.countries[iso3].name;
  share();
  turnTo(iso3);
}

// Below this width the country opens as a sheet over the lower part of the map, not as a side panel. Matches style.css.
const narrow = matchMedia('(max-width: 900px)');
// How much of the map the country panel and the key hide.
const covered = () => (narrow.matches ? { left: 0, right: 0, bottom: Math.round($('map').clientHeight * 0.55) } : { left: $('legend').offsetWidth + 18, right: $('panel').offsetWidth, bottom: 0 });
// The zoom at which the globe is this many pixels wide, at the opening latitude.
const across = (px) => 2.3 + Math.log2(px / 690);

// Without a country, the whole globe sits clear of the key and the welcome card, until the reader moves it.
let moved = false;
function frame() {
  if (!map || selected || moved) return;
  const key = $('legend').offsetHeight, w = $('map').clientWidth, h = $('map').clientHeight;
  const bottom = narrow.matches && key ? key + 16 : 0;
  map.jumpTo({ padding: { left: 0, right: 0, bottom }, zoom: Math.min(3, Math.max(0.3, across(Math.min(h - bottom, w - (narrow.matches ? 0 : 560)) * 0.9))) });
}

// On small screens the sheet has two heights. Tapping its grip, or dragging it, switches between them.
function stretch(tall) {
  document.body.classList.toggle('tall', tall);
  $('grip').textContent = tall ? 'Show map' : 'Show more';
  $('grip').setAttribute('aria-expanded', String(tall));
}
{
  const grip = $('grip'), main = grip.parentElement;
  let from = null, far = 0;
  grip.onpointerdown = (e) => { from = e.clientY; far = 0; grip.setPointerCapture(e.pointerId); };
  grip.onpointermove = (e) => {
    if (from === null) return;
    far = e.clientY - from;
    if (Math.abs(far) > 6) main.style.setProperty('--drag', `${-far}px`);
  };
  grip.onpointerup = grip.onpointercancel = () => {
    from = null;
    main.style.removeProperty('--drag');
    if (Math.abs(far) > 40) stretch(far < 0);
  };
  grip.onclick = () => { if (Math.abs(far) <= 40) stretch(!document.body.classList.contains('tall')); far = 0; };
}
narrow.onchange = () => { map?.resize(); if (selected) turnTo(selected); else frame(); };

// Turns the globe towards these countries without coming closer.
function face(iso3s) {
  const rad = Math.PI / 180, at = iso3s.map(centre).filter(Boolean);
  if (!drawn || !at.length) return;
  const sum = (f) => at.reduce((a, [x, y]) => a + f(x * rad, y * rad), 0);
  const x = sum((a, b) => Math.cos(b) * Math.cos(a)), y = sum((a, b) => Math.cos(b) * Math.sin(a)), z = sum((a, b) => Math.sin(b));
  map.easeTo({ center: [Math.atan2(y, x) / rad, Math.atan2(z, Math.hypot(x, y)) / rad], duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 900 });
}

// Outlines and centres the country. The panel never waits for this.
function turnTo(iso3) {
  const b = drawn && bounds(iso3);
  if (b) {
    const cover = covered(), size = Math.min($('map').clientWidth - cover.left - cover.right, $('map').clientHeight - cover.bottom);
    map.setFilter('selected', ['==', ['get', 'iso3'], iso3]);
    if ($('map').hidden) return; // the table covers it: showTable turns the globe when it comes back
    // Stops short of zoom 4, where MapLibre 6.23 leaves out part of the map around Ireland.
    map.easeTo({
      center: [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2],
      zoom: layer.theme === 'trade' ? (narrow.matches ? across(size * 0.95) : 1.7) : Math.min(3.9, Math.max(narrow.matches ? 0.6 : 1.6, Math.log2((0.4 * size) / Math.max(b[2] - b[0], b[3] - b[1], 1)))),
      padding: cover,
      duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 900,
    });
  }
}

// Reading pages (a country's profile, or the methods) cover the globe or table; going back shows them as they were.
function showPage(kind) {
  if (kind && !page) from.page = mark();
  if (kind) { welcome(false); play(false); }
  const closing = page && !kind;
  page = kind;
  const back = leave;
  if (kind === 'profile') withDetail($('page'), [selected], () => { renderProfile($('page'), atlas, selected, back, { shapes, onTrade: seeTrade, onCountry: select }); contents($('page')); addCite($('page'), atlas, `${atlas.countries[selected].name}: country profile`); });
  if (kind === 'compare') {
    others = others.filter((k) => k !== selected);
    const picked = selected ? [selected, ...others] : [];
    withDetail($('page'), picked, () => { renderCompare($('page'), atlas, picked, { search, onBack: back, onChange: ([first, ...rest]) => { others = rest; if (first !== selected) select(first); else showPage('compare'); } }); contents($('page')); if (picked.length > 1) addCite($('page'), atlas, `${picked.map((k) => atlas.countries[k].name).join(', ')}: side by side`); });
  }
  if (['modality', 'charts', 'grid', 'methods', ...Object.keys(KINDS)].includes(kind) || !kind) latest.delete($('page'));
  if (kind === 'modality') {
    renderModality($('page'), atlas, modality, {
      shapes,
      analysis: () => load('index/modalities.json'),
      onBack: back,
      onPick: (m) => { modality = m; showPage('modality'); $('pick')?.focus({ preventScroll: true }); },
      onCountry: (k) => { page = ''; $('page').hidden = true; select(k); },
      onGrid: () => showPage('grid'),
    });
  }
  if (KINDS[kind]) {
    (kind === 'medicine' ? renderMedicine : renderFirm)($('page'), atlas, firm, { shapes, onBack: back, onMap: map && (() => company(firm.name, false, false, kind)), onCountry: (k) => { page = ''; $('page').hidden = true; select(k); } });
  }
  if (kind === 'grid') {
    const open = (k) => { page = ''; $('page').hidden = true; select(k); };
    renderGrid($('page'), atlas, { region: $('region').value, regions }, {
      onBack: back, onTable: () => { go('table'); $('to-headlines').focus(); }, onCountry: open, onModality: (m) => { modality = m; showPage('modality'); },
      onRegion: (r) => { $('region').value = r; if (!$('table').hidden) fillTable(); showPage('grid'); $('gridregion').focus(); },
      onCell: (k, m) => { choose('manufacturing', `modality/${m}`, 'any'); open(k); },
    });
  }
  if (kind === 'charts') {
    renderCharts($('page'), atlas, { off: charts.off || selected, line: charts.line || selected }, {
      products: () => load('index/products.json'), onBack: back,
      onOff: (k) => { charts.off = k; share(); }, onLine: (k) => { charts.line = k; share(); },
      onModality: (m) => { modality = m; showPage('modality'); },
    });
  }
  if (kind === 'methods') renderMethods($('page'), atlas, back);
  if ([...Object.keys(KINDS), 'methods'].includes(kind)) contents($('page'));
  if (KINDS[kind] || ['modality', 'charts', 'grid', 'methods'].includes(kind)) addCite($('page'), atlas, KINDS[kind] ? `${firm.name}: makers on record` : kind === 'modality' ? modality ? `${atlas.taxonomy.modalities[modality].label}: modality` : 'Where each modality is made' : NAMES[kind]);
  $('page').hidden = !kind;
  if (kind) { $('page').scrollTop = 0; $('page').focus({ preventScroll: true }); } else map?.resize();
  if (closing) refocus(from.page);
  share();
}

// Back to the view before this page. A page opened from a link has none, so it just closes.
const leave = () => (history.state?.depth ? history.back() : showPage(''));

function close() {
  $('panel').hidden = true;
  selected = null;
  document.body.classList.remove('open');
  map?.resize();
  $('search').value = '';
  flows();
  if (layer.theme === 'trade' && !$('table').hidden) fillTable();
  if (!page) refocus(from.panel);
  share();
  if (!drawn) return;
  map.setFilter('selected', ['==', ['get', 'iso3'], '-']);
  moved = false;
  map.easeTo({ padding: { left: 0, right: 0, bottom: 0 }, duration: 0 });
  if (narrow.matches) frame();
  else moved = true; // a wide window keeps the place the reader was looking at
}

const onMap = () => (firm ? firm.layer ??= (firm.kind === 'medicine' ? medicineLayer : firmLayer)(atlas, firm) : layer); // what the globe and its key show
// Whether the globe colours only the countries that pass the table's filters. Trade lines and single companies or medicines show everyone.
let narrowed = false;
const filtersOn = () => Object.keys(FILTERS).filter((id) => id !== 'least' && $(id).value);
const limited = () => narrowed && !firm && layer.theme !== 'trade' && filtersOn().length > 0;
const searched = () => ['in', ['get', 'iso3'], ['literal', list.filter(([, c]) => onMap().bin(c) === -2 && !(limited() && !passes(c))).map(([k]) => k)]];
const unsure = () => ['in', ['get', 'iso3'], ['literal', list.filter(([, c]) => onMap().unsure?.(c) && !(limited() && !passes(c))).map(([k]) => k)]];
const paint = () => { const l = onMap(), some = limited(); return ['match', ['get', 'iso3'], ...list.flatMap(([k, c]) => [k, some && !passes(c) ? OUTSIDE : colour(l.bin(c), l.ramp)]), some ? OUTSIDE : colour(-1)]; };
function widen() { narrowed = false; draw(); share(); }

// The table has the country card's seven headings, so both tell the same story. Sort keys follow the headline shown.
const started = (c, from) => (c.trends?.started ?? []).slice(from, from + 3 || undefined).reduce((a, b) => a + b, 0);
const items = (c, dim) => new Set(Object.entries(c.cells ?? {}).filter(([k, x]) => k.startsWith(dim) && x.records && !x.shared).map(([k]) => k.split('/')[1])).size;
const SORT = {
  regulator: (c) => layers.find((l) => l.id === 'regulatory').order(c), research: (c) => c.trials?.total ?? 0,
  trend: (c) => (started(c, 0) >= atlas.taxonomy.coverage_min_trials ? started(c, -3) / started(c, 0) : -1),
  manufacturing: (c) => items(c, 'modality'), certainty: (c) => c.profile?.certainty.well ?? 0, // treatment has three answers, so it sorts by its words
};
// The table says each headline in a few words. The full headline shows on pointing and on the country's card.
const pill = (text, b, ramp) => { const c = colour(b, ramp), [r, g, l] = [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16)); return `<span class="pill" style="background:${c};color:${r * 0.3 + g * 0.59 + l * 0.11 < 125 ? '#fff' : '#1c1a18'}">${text}</span>`; };
const SHORT = {
  regulator: (c, s) => { const l = layers.find((x) => x.id === 'regulatory'), b = l.bin(c); return b < 0 ? 'Not listed' : pill(['Transitional list', 'Maturity level 3', 'Maturity level 4', 'WHO-Listed'][b] ?? esc(s.headline), b, l.ramp); },
  research: (c) => (c.trials?.total ? pill(c.trials.total.toLocaleString('en-GB'), layers.find((x) => x.id === 'trials').bin(c)) : 'None listed'),
  trend: (c, s) => esc({ 'Too few trials': 'Too few', 'No trials to compare': 'No trials', 'No clear change': 'Unclear' }[s.headline] ?? s.headline.replace(' trial starts', '')),
  manufacturing: (c, s) => { const n = Number(/for (\d+) of/.exec(s.headline)?.[1]); return n ? pill(`${n} of ${Object.keys(atlas.taxonomy.modalities).length}`, n > 10 ? 2 : n > 5 ? 1 : 0) : esc(s.headline.replace(', no modality', '')); },
  // Three separate questions, so three separate answers. One that nobody has collected is left out, as the heading says.
  treatment: (c, s) => s.headline.split('; ').map((x) => x.split(': ')).filter(([, v]) => v && v !== 'not collected').map(([k, v]) => `<span class="bit">${esc(k[0].toUpperCase() + k.slice(1))} <b>${esc(v.replace(/ of \d+ areas/, '').replace(' list', '').replace(' records', ''))}</b></span>`).join('') || esc(s.headline),
  certainty: (c, s) => esc(s.headline.replace(' headings well supported', '')),
};
const OLD = { regulatory: 'regulator', trials: 'research', made: 'manufacturing', treated: 'treatment' }; // sort names in older links
const headings = Object.entries(atlas.taxonomy.profile_headings ?? {}).map(([q, label]) => ({
  id: q, label, order: SORT[q], profile: true, words: (c) => c.profile?.[q].headline ?? '', quiet: (c) => c.profile?.[q].status !== 'ok',
  cell: SHORT[q],
  sub: `${{ treatment: `of ${Object.keys(atlas.taxonomy.areas).length} areas, where collected, `, manufacturing: 'modalities, ', research: 'open trials, ', certainty: 'of 6 headings, ' }[q] ?? ''}as of ${asOf(atlas, ['manufacturing', 'treatment', 'certainty'].includes(q) ? [] : atlas.heading_sources?.[q] ?? [])}`,
}));

// Cells with at least one record of the country's own.
const entries = (c, dim) => Object.entries(c.cells ?? {}).filter(([k, x]) => k.startsWith(dim) && x.records && !x.shared).length;

const regions = [...new Set(list.map(([, c]) => c.region).filter(Boolean))].sort();
$('region').parentElement.hidden = !regions.length;

// Table filters. A country must meet every one chosen. The address keeps each under its id.
const listed = (c, ...s) => c.regulatory.some((r) => s.includes(r.status));
const REG = { wla: ['WHO-Listed Authority', (c) => listed(c, 'WLA')], ml: ['WHO maturity level 3 or 4', (c) => listed(c, 'ML3', 'ML4')], any: ['On any WHO list', (c) => c.regulatory.length || c.transitional] };
const LEAST = { '': 'Any record', T2: 'Likely or official', T1: 'Official record' };
const FILTERS = {
  region: [['', 'All'], ...regions.map((r) => [r, r])],
  reg: [['', 'Any'], ...Object.entries(REG).map(([k, [label]]) => [k, label])],
  makes: [['', 'Any or none'], ...Object.entries(atlas.taxonomy.modalities).map(([k, v]) => [k, v.label])],
  least: Object.entries(LEAST),
  open: [['', 'Any number'], ...[20, 100, 500].map((k) => [String(k), `${k} or more`])],
};
for (const [id, choices] of Object.entries(FILTERS)) $(id).innerHTML = options(choices, '');
// One filter in words, such as “Region: Africa”.
const chosen = (id) => `${$(id).parentElement.firstChild.textContent.trim()}${id === 'makes' ? '' : ':'} ${$(id).selectedOptions[0].textContent}${id === 'makes' && $('least').value ? ` (${$('least').selectedOptions[0].textContent.toLowerCase()})` : ''}`;
const bestTier = (c, item) => ['T1', 'T2', 'T3'].find((t) => Object.entries(c.cells ?? {}).some(([k, x]) => k.startsWith(`modality/${item}/`) && x.tier === t));
function passes(c) {
  const v = Object.fromEntries(Object.keys(FILTERS).map((id) => [id, $(id).value]));
  return (!v.region || c.region === v.region) && (!v.reg || REG[v.reg][1](c)) && (!v.open || (c.trials?.total ?? 0) >= Number(v.open))
    && (!v.makes || (bestTier(c, v.makes) ?? 'T9') <= (v.least || 'T3'));
}
let sort = { by: 'name', down: false }; // by name until the reader asks, so the table never opens as a ranking

function fillTable() {
  const one = layer.theme === 'trade' && selected && whole.has(selected) ? atlas.countries[selected] : null;
  $('filters').hidden = Boolean(one);
  if (one) { // the same partners as the lines on the globe
    const [, group, way] = layer.id.split('/');
    $('rows').innerHTML = `<div class="partnerlist"><h2>${esc(one.name)}</h2><p>${layer.label}, ${esc(layer.asOf)}. Trade does not show where goods were made.</p>${partnerTable(atlas, one, group, way)}</div>`;
    return;
  }
  // The chosen map joins the headings unless one of them already shows it, so the table matches the globe.
  const extra = ['regulatory', 'trials'].includes(layer.id) || layer.theme === 'trade' || (layer.id === 'overview' && !layer.ramp) ? [] : [{ ...layer, label: layer.id === 'overview' ? 'Overview' : layer.label, sub: `as of ${layer.asOf}`, words: layer.text, quiet: (c) => layer.bin(c) < 0 }];
  // Filtering by a modality shows the evidence for it, unless the map's own column already does.
  const made = $('makes').value && layers.find((l) => l.id === `evidence/modality/${$('makes').value}/any`);
  if (made && made !== layer) extra.push({ ...made, sub: `as of ${made.asOf}`, words: made.text, quiet: (c) => made.bin(c) < 0 });
  const filtered = filtersOn().length;
  if (!filtered) narrowed = false;
  $('least').parentElement.hidden = !$('makes').value;
  $('unfilter').hidden = !filtered;
  $('fold').textContent = filtered ? `Filters (${filtered} on)` : 'Filters';
  const cols = [{ id: 'name', label: 'Country' }, ...extra, ...headings];
  const pick = cols.slice(1).map((x) => [x.id, x.label]);
  const columns = `${layer.id} ${made?.id ?? ''}`;
  if ($('col').dataset.layer !== columns) { // a phone shows one column at a time, starting with the map's
    $('col').innerHTML = options(pick, made ? made.id : layer.id === 'trials' ? 'research' : pick[0]?.[0]);
    $('col').dataset.layer = columns;
  }
  const only = $('col').value;
  if (!cols.some((x) => x.id === sort.by)) sort = { by: 'name', down: false }; // a layer's column goes when another layer is chosen
  const by = cols.find((x) => x.id === sort.by);
  const blank = (c) => !(c.coverage ?? []).length && !c.trials?.total && !c.regulatory.length && !entries(c, '') && !c.decrs && !(extra[0] && extra[0].bin(c) !== -1);
  const rows = list.filter(([, c]) => passes(c) && !($('known').checked && blank(c)));
  if (by.order) rows.sort((a, b) => (sort.down ? -1 : 1) * (by.order(a[1]) - by.order(b[1]))); // equal values stay in name order
  else if (by.words) rows.sort((a, b) => by.quiet(a[1]) - by.quiet(b[1]) || (sort.down ? -1 : 1) * by.words(a[1]).localeCompare(by.words(b[1])));
  else if (sort.down) rows.reverse();
  const arrow = (x) => (x !== by ? '↕' : sort.down ? '▼' : '▲');
  const state = (x) => (x !== by ? 'none' : sort.down ? 'descending' : 'ascending');
  const off = (x) => (x.id === 'name' || x.id === only ? '' : 'off');
  const head = (x) => `<th scope="col" class="${off(x)}" aria-sort="${state(x)}"><button data-sort="${esc(x.id)}">${esc(x.label)}<i aria-hidden="true">${arrow(x)}</i></button>${x.sub ? `<span>${esc(x.sub)}</span>` : ''}</th>`;
  const value = (x, c) => `<td class="${off(x)} ${x.quiet?.(c) ? 'quiet' : ''}" ${x.cell ? `title="${esc(x.words(c))}"` : ''}>${x.cell && c.profile ? x.cell(c, c.profile[x.id]) : x.profile ? esc(x.words(c)) : x.id === 'overview' && layer.bin(c) >= 0 ? pill(x.words(c), layer.bin(c), layer.ramp) : x.words(c)}</td>`;
  $('rows').innerHTML = `${layer.theme === 'trade' ? '<p>Choose a country to list its trade partners.</p>' : ''}<table><thead><tr>${cols.map(head).join('')}</tr></thead><tbody>${rows.map(([k, c]) => `<tr><td><button data-iso="${k}">${esc(c.name)}</button></td>${cols.slice(1).map((x) => value(x, c)).join('')}</tr>`).join('')}</tbody></table>`;
  renderUse($('use'), { count: filtered ? rows.length : 0, most: MOST, byRegulator: Boolean($('reg').value), globe: Boolean(map) && layer.theme !== 'trade' }, {
    onGlobe: () => { narrowed = true; if (firm) dropCompany(); showTable(false); draw(); $('to-globe').focus(); },
    onCompare: () => { const [first, ...rest] = rows.map(([k]) => k); others = rest; select(first); showPage('compare'); },
    onSave: () => save(fileName(atlas), toCsv(filteredRows(atlas, rows, $('makes').value))),
  });
  $('shown').textContent = `Showing ${rows.length} of ${list.length} countries and territories.${$('known').checked && !filtered ? ' The rest have no data yet.' : ''}${['manufacturing', 'treatment', 'certainty', 'coverage', 'overview'].includes(sort.by) ? ' More entries can mean more searching, not more capability.' : ''}${filtered ? ' A country can be missing because this site lacks evidence, not because it lacks the capability.' : ''}`;
}

function sortBy(id) {
  sort = { by: id, down: sort.by === id ? !sort.down : !['name', 'focus'].includes(id) }; // numbers and tiers start with the most
  fillTable();
  $('rows').querySelector(`[data-sort="${id}"]`).focus();
  share();
}

// The modality the current layer is about, if any.
const topic = () => (layer.item?.startsWith('modality/') ? layer.item.split('/')[1] : null);

let unfolded = false; // whether the reader opened the map's notes; kept from one map to the next
function draw() {
  const layer = onMap();
  if (!layer.years) play(false);
  $('legend').innerHTML = `<h2>${layer.label}</h2>${layer.ask ? `<p class="ask">${layer.ask}</p>` : ''}<ul>${layer.key ?? layer.legend.map(([b, t]) => `<li>${b === 'unsure' ? `<i class="unsure" style="background-color:${colour(2, layer.ramp)}"></i>` : `<i class="${b === -2 ? 'spotted' : ''}" style="background-color:${colour(b, layer.ramp)}"></i>`}${t}</li>`).join('')}${limited() ? narrowKey(list.filter(([, c]) => !passes(c)).length) : ''}</ul>${limited() ? narrowNote(list.filter(([, c]) => passes(c)).length, filtersOn().map(chosen)) : ''}${layer.years ? yearControl(layer) : ''}${layer.places ?? ''}<p class="date">Data as of ${esc(layer.asOf)}.</p><details${unfolded ? ' open' : ''}><summary>About this map</summary><p>${layer.note}</p></details>${firm ? `<p class="actions"><button id="detail">${firm.kind === 'medicine' ? 'See the companies' : 'See what it makes'}</button> <button id="drop">Clear</button></p>` : topic() ? '<button id="both">Research next to manufacturing</button>' : ''}`;
  $('legend').querySelector('details').ontoggle = (e) => { unfolded = e.target.open; };
  $('year')?.addEventListener('input', (e) => { play(false); toYear(layer.years[e.target.value]); });
  $('play')?.addEventListener('click', () => play(!playing));
  $('detail')?.addEventListener('click', () => showPage(firm.kind));
  $('drop')?.addEventListener('click', dropCompany);
  $('widen')?.addEventListener('click', () => { widen(); $('theme').focus(); });
  for (const b of $('legend').querySelectorAll('[data-iso]')) b.onclick = () => select(b.dataset.iso);
  $('both')?.addEventListener('click', () => { modality = topic(); showPage('modality'); });
  if (!$('table').hidden) fillTable();
  if (drawn) {
    map.setPaintProperty('land', 'fill-color', paint());
    map.setFilter('searched', searched());
    map.setFilter('unsure', unsure());
  }
}

// The year slider, in the key of the yearly trial map. Moving it changes only what differs, so the slider keeps the reader's hold on it.
let playing = null;
const yearControl = ({ years, axis }) => `<div class="year"><label for="year">Year <output id="yearnow">${axis}</output></label><input id="year" type="range" min="0" max="${years.length - 1}" value="${years.indexOf(Number(axis))}" aria-valuetext="${axis}"><button id="play">${playing ? 'Pause' : 'Play'}</button></div>`;
function toYear(year) {
  layer = layers.find((l) => l.id === `starts/${year}`) ?? layer;
  $('legend').querySelector('h2').textContent = layer.label;
  $('yearnow').textContent = $('axis').value = layer.axis;
  $('year').value = layer.years.indexOf(Number(year));
  $('year').setAttribute('aria-valuetext', layer.axis);
  if (drawn) map.setPaintProperty('land', 'fill-color', paint());
  share();
}
function play(on) {
  clearInterval(playing);
  playing = null;
  if (on) {
    const { years } = layer;
    if (Number(layer.axis) === years.at(-1)) toYear(years[0]);
    playing = setInterval(() => { const i = years.indexOf(Number(layer.axis)) + 1; toYear(years[i]); if (i >= years.length - 1) play(false); }, 900);
  }
  if ($('play')) $('play').textContent = on ? 'Pause' : 'Play';
}

function showTable(on) {
  $('table').hidden = !on;
  $('map').hidden = $('legend').hidden = on;
  if (on) play(false);
  if (on) fillTable();
  else { map?.resize(); if (selected) turnTo(selected); }
  share();
}

// Shown on arrival at the plain address, and again from the site's title. Any choice puts it away.
function welcome(on) {
  if (on === !$('welcome').hidden) return;
  $('welcome').hidden = !on;
  document.body.classList.toggle('hello', on);
  if (on) renderWelcome($('welcome'), atlas, { onClose: () => { welcome(false); $('to-globe').focus(); }, onFind: () => $('search').focus(),
    // A finding shows the map it describes, and the card stays open.
    onTurn: ({ layer: id, at }) => {
      const to = layers.find((l) => l.id === id && l.ready);
      if (!to) return false;
      layer = to;
      menus(); draw(); share(); face(at);
      return true;
    } });
  map?.resize();
  frame();
}

function go(to) {
  welcome(false);
  if (to === 'modality') modality = ''; // the maps of all of them
  if (['compare', 'modality', 'charts', 'grid', 'methods'].includes(to)) return showPage(to);
  if (page) showPage('');
  if (map) showTable(to === 'table');
  $(to ? 'to-table' : 'to-globe').focus();
}

$('theme').onchange = (e) => choose(e.target.value, layer.item, layer.axis);
$('item').onchange = (e) => choose(layer.theme, e.target.value, layer.axis);
$('axis').onchange = (e) => choose(layer.theme, layer.item, e.target.value);
for (const x of document.querySelectorAll('nav [data-view]')) x.onclick = () => go(x.dataset.view);
$('rows').onclick = (e) => {
  const b = e.target.closest('button');
  if (b?.dataset.iso) select(b.dataset.iso);
  if (b?.dataset.sort) sortBy(b.dataset.sort);
};
for (const id of ['col', 'known', ...Object.keys(FILTERS)]) $(id).onchange = () => { fillTable(); share(); };
$('download').href = DOWNLOAD;
$('to-grid').onclick = () => { showPage('grid'); $('page').querySelector('.tabs [aria-pressed=true]').focus({ preventScroll: true }); };
$('fold').onclick = () => $('fold').setAttribute('aria-expanded', String($('filters').classList.toggle('unfolded')));
$('unfilter').onclick = () => { for (const id of Object.keys(FILTERS)) $(id).value = ''; fillTable(); share(); $('region').focus(); };
// A company's name opens its page, wherever it is listed.
document.querySelector('main').addEventListener('click', (e) => { const b = e.target.closest('[data-firm]'); if (b) company(b.dataset.firm, true); });
addEventListener('keydown', (e) => e.key === 'Escape' && (page ? leave() : selected && close()));

// Everything in the address except the country and view, which need the globe to be ready.
function settings(asked) {
  layer = layers.find((l) => l.ready && l.id === asked.get('layer')) ?? layers[0];
  for (const [id, choices] of Object.entries(FILTERS)) $(id).value = choices.some(([v]) => v === asked.get(id)) ? asked.get(id) : '';
  narrowed = asked.get('only') === '1';
  $('known').checked = asked.get('known') !== '0';
  const by = (asked.get('sort') ?? 'name').replace(/^-/, '');
  sort = { by: OLD[by] ?? by, down: (asked.get('sort') ?? '').startsWith('-') };
  for (const k of Object.keys(charts)) charts[k] = atlas.countries[asked.get(k)] ? asked.get(k) : '';
  modality = atlas.taxonomy.modalities[asked.get('modality')] ? asked.get('modality') : '';
  others = [...new Set((asked.get('with') ?? '').toUpperCase().split(','))].filter((k) => atlas.countries[k]).slice(0, MOST - 1);
  const kind = Object.keys(KINDS).find((k) => asked.get(k)), name = asked.get(kind);
  if (!kind) firm = asking = null;
  else if (firm?.name !== name || firm.kind !== kind) { firm = null; company(name, asked.get('view') === kind, true, kind); }
  menus();
  draw();
}

function restore(asked) {
  const country = (asked.get('country') ?? '').toUpperCase(), to = asked.get('view') ?? '';
  const known = atlas.countries[country];
  const next = ['modality', 'charts', 'grid', 'methods', 'compare'].includes(to) || (to === 'profile' && known) || (KINDS[to] && firm) ? to : '';
  if (map && !next) showTable(to === 'table'); // a page leaves whatever is underneath it alone
  if (!next && page) showPage('');
  if (known && country !== selected) select(country);
  else if (!known && selected) close();
  if (next) showPage(next);
  welcome(Boolean(map) && !location.hash);
}
settings(read());
addEventListener('popstate', () => {
  const asked = read();
  if (!history.state) history.replaceState({ depth: depth + 1 }, ''); // a link inside the site, not a step back
  settings(asked);
  shown = null; // this view is already a step, so it is not added again
  restore(asked);
  share();
});

function overTrade(iso3) {
  if (!selected) return 'Choose a country to see its trade';
  if (iso3 === selected) return 'Chosen country';
  return tradeTip(atlas, atlas.countries[selected], layer, iso3) || 'Not among the ten largest partners';
}

// An arrowhead pointing along the line, with a pale edge so it shows over a line of any width.
function arrowhead() {
  const n = 36, g = Object.assign(document.createElement('canvas'), { width: n, height: n }).getContext('2d');
  g.fillStyle = '#1c1a18'; g.strokeStyle = '#fdfaf6'; g.lineWidth = 3; g.lineJoin = 'round';
  g.moveTo(4, 5); g.lineTo(33, n / 2); g.lineTo(4, n - 5); g.lineTo(11, n / 2); g.closePath();
  g.stroke(); g.fill();
  return g.getImageData(0, 0, n, n);
}

// Dots, so "searched, nothing found" does not rest on colour alone.
function spots() {
  const n = 8, g = Object.assign(document.createElement('canvas'), { width: n, height: n }).getContext('2d');
  g.fillStyle = SPOT;
  for (const [x, y] of [[2, 2], [6, 6]]) { g.beginPath(); g.arc(x, y, 1.2, 0, 7); g.fill(); }
  return g.getImageData(0, 0, n, n);
}

// Pale diagonal stripes over a band's colour: the band is provisional.
function stripes() {
  const n = 16, g = Object.assign(document.createElement('canvas'), { width: n, height: n }).getContext('2d');
  g.strokeStyle = PAPER;
  g.lineWidth = 4;
  for (const x of [-n, 0, n]) { g.moveTo(x, n); g.lineTo(x + n, 0); }
  g.stroke();
  return g.getImageData(0, 0, n, n);
}
try {
  map = new GlobeMap({
    container: 'map',
    style: {
      version: 8, projection: { type: 'globe' }, sources: { c: { type: 'geojson', data: shapes }, flows: { type: 'geojson', data: { type: 'FeatureCollection', features: [] } } },
      layers: [
        { id: 'sea', type: 'background', paint: { 'background-color': '#fdfaf6' } },
        { id: 'land', type: 'fill', source: 'c', paint: { 'fill-color': paint(), 'fill-antialias': false } },
        { id: 'borders', type: 'line', source: 'c', paint: { 'line-color': '#9a8e80', 'line-width': 0.8 } },
        { id: 'selected', type: 'line', source: 'c', filter: ['==', ['get', 'iso3'], '-'], paint: { 'line-color': '#b00518', 'line-width': 3 } },
        { id: 'flows', type: 'line', source: 'flows', filter: ['==', ['get', 'kind'], 'line'], layout: { 'line-cap': 'round' }, paint: { 'line-color': '#1c1a18', 'line-width': ['get', 'width'], 'line-opacity': 0.75 } },
        { id: 'heads', type: 'symbol', source: 'flows', filter: ['==', ['get', 'kind'], 'head'], layout: { 'symbol-placement': 'line-center', 'icon-image': 'arrow', 'icon-allow-overlap': true, 'icon-size': ['+', 0.8, ['/', ['get', 'width'], 10]] } },
      ],
    },
    center: [30, 28], zoom: 1, minZoom: 0.3, maxZoom: 6, attributionControl: false,
    locale: { 'Map.Title': 'Globe. To open a country without a mouse, use the Find box or the table.' },
  });
  map.addControl(new NavigationControl({ showCompass: false }), 'top-left');
  map.on('styleimagemissing', (e) => e.id === 'arrow' && !map.hasImage('arrow') && map.addImage('arrow', arrowhead(), { pixelRatio: 2 }));
  for (const e of ['dragstart', 'zoomstart']) map.on(e, (x) => { if (x.originalEvent) moved = true; });
  frame();
  map.on('load', () => {
    // The patterns are added before the layers that use them. Asked for later, they reach only some of the map's tiles.
    map.addImage('spots', spots());
    map.addImage('stripes', stripes(), { pixelRatio: 2 });
    map.addLayer({ id: 'searched', type: 'fill', source: 'c', filter: searched(), paint: { 'fill-pattern': 'spots' } }, 'borders');
    map.addLayer({ id: 'unsure', type: 'fill', source: 'c', filter: unsure(), paint: { 'fill-pattern': 'stripes' } }, 'borders');
    drawn = true;
    flows();
    draw(); // the layer may have changed while loading
    if (selected) turnTo(selected);
    else if (firm) face(firm.places);
  });
  map.on('mousemove', 'land', (e) => {
    const p = e.features[0].properties, c = atlas.countries[p.iso3], tip = $('tip');
    map.getCanvas().style.cursor = c ? 'pointer' : '';
    tip.innerHTML = `<strong>${esc(p.name)}</strong><br>${c ? (firm ? onMap().text(c) : layer.theme === 'trade' ? overTrade(p.iso3) : `${layer.text(c)}${limited() && !passes(c) ? '<br>Outside your filters' : ''}`) : 'Not reported separately by the sources used'}`;
    tip.style.left = `${Math.min(e.point.x + 14, $('map').clientWidth - 250)}px`;
    tip.style.top = `${e.point.y + 14}px`;
    tip.hidden = false;
  });
  map.on('mouseleave', 'land', () => { $('tip').hidden = true; map.getCanvas().style.cursor = ''; });
  map.on('click', 'land', (e) => { const k = e.features[0].properties.iso3; if (atlas.countries[k]) select(k); });
} catch {
  // No WebGL2: the table carries the same data.
  map = null;
  showTable(true);
  $('to-globe').hidden = true;
}
restore(read());
write();
