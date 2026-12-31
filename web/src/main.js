import '@fontsource/ibm-plex-sans/400.css';
import '@fontsource/ibm-plex-sans/500.css';
import '@fontsource/ibm-plex-sans/600.css';
import '@fontsource/ibm-plex-mono/400.css';
import 'maplibre-gl/dist/maplibre-gl.css';
import './style.css';
import { Map as GlobeMap, NavigationControl, setWorkerUrl } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { MOST, renderCompare } from './compare.js';
import { colour, GLOBE, HATCH, makeLayers } from './layers.js';
import { renderMethods } from './methods.js';
import { renderModality } from './modality.js';
import { renderPanel } from './panel.js';
import { renderProfile } from './profile.js';
import { makeSearch } from './search.js';
import { day, esc } from './text.js';

setWorkerUrl(workerUrl);
const $ = (id) => document.getElementById(id);
const load = async (f) => {
  const r = await fetch(`${import.meta.env.BASE_URL}data/${f}?v=${__DATA_VERSION__[f]}`);
  if (!r.ok) throw new Error(`${f}: ${r.status}`);
  return r.json();
};

const [atlas, shapes] = await Promise.all([load('atlas.json'), load('countries.geojson')]);
const layers = makeLayers(atlas);
const list = Object.entries(atlas.countries).sort((a, b) => a[1].name.localeCompare(b[1].name));
const find = makeSearch(atlas.countries);
// Links look like #country=EGY&layer=trials&view=table. The older #EGY still works.
const hash = location.hash.slice(1);
const asked = new URLSearchParams(hash.includes('=') ? hash : { country: hash });
let layer = layers.find((l) => l.ready && l.id === asked.get('layer')) ?? layers[0];
let map = null;
let selected = null;
let page = ''; // the reading page on show: profile, compare, modality, methods or none
let modality = Object.keys(atlas.taxonomy.modalities)[0]; // the one on the modality page
let others = []; // countries compared with the selected one
let drawn = false; // the globe accepts changes only once it has loaded

// Three menus: what to show, then for which modality or area, then at which stage. The last two hide when unused.
const options = (items, value) => items.map(([v, t]) => `<option value="${v}" ${v === value ? 'selected' : ''}>${esc(t)}</option>`).join('');
function menus() {
  const mine = layers.filter((l) => l.theme === layer.theme && l.ready);
  const items = [...new Map(mine.filter((l) => l.item).map((l) => [l.item, l])).values()];
  const groups = [...new Set(items.map((l) => l.group))];
  const axes = mine.filter((l) => l.item === layer.item && l.axis);
  const list = (g) => options(items.filter((l) => l.group === g).map((l) => [l.item, l.itemLabel]), layer.item);
  $('theme').innerHTML = options(Object.entries(GLOBE).filter(([t]) => layers.some((l) => l.theme === t && l.ready)), layer.theme);
  $('item').innerHTML = groups.map((g) => (g ? `<optgroup label="${g}">${list(g)}</optgroup>` : list(g))).join('');
  $('axis').innerHTML = options(axes.map((l) => [l.axis, l.axisLabel]), layer.axis);
  $('item').parentElement.hidden = !items.length;
  $('axisname').textContent = layer.theme === 'treatment' ? 'Question' : 'Stage';
  $('axis').parentElement.hidden = axes.length < 2;
}

// Keeps the modality, area or stage where the new choice also has it.
function choose(theme, item, axis) {
  const mine = layers.filter((l) => l.theme === theme && l.ready);
  const same = mine.filter((l) => l.item === item);
  const pool = same.length ? same : mine;
  layer = pool.find((l) => l.axis === axis) ?? pool[0];
  menus();
  draw();
  share();
}
$('names').innerHTML = list.map(([, c]) => `<option value="${esc(c.name)}">`).join('');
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

function share() {
  const p = new URLSearchParams();
  if (selected) p.set('country', selected);
  if (layer !== layers[0]) p.set('layer', layer.id);
  if (page) p.set('view', page);
  if (page === 'modality') p.set('modality', modality);
  if (page === 'compare' && others.length) p.set('with', others.join());
  else if (!$('table').hidden && map) p.set('view', 'table');
  if (!$('table').hidden) {
    if ($('region').value) p.set('region', $('region').value);
    if ($('known').checked) p.set('known', '1');
    if (sort.by !== 'name' || sort.down) p.set('sort', `${sort.down ? '-' : ''}${sort.by}`);
  }
  history.replaceState(null, '', `${location.pathname}${location.search}${p.size ? `#${p}` : ''}`);
}

function select(iso3) {
  selected = iso3;
  $('miss').textContent = '';
  renderPanel($('panel'), atlas, iso3, close, () => showPage('profile'), () => showPage('compare'));
  if (page) showPage(page === 'compare' ? page : 'profile');
  document.body.classList.add('open');
  map?.resize();
  $('panel').focus({ preventScroll: true });
  $('search').value = atlas.countries[iso3].name;
  share();
  turnTo(iso3);
}

// Outlines and centres the country. The panel never waits for this.
function turnTo(iso3) {
  const b = drawn && bounds(iso3);
  if (b) {
    const wide = innerWidth > 720;
    map.setFilter('selected', ['==', ['get', 'iso3'], iso3]);
    map.easeTo({
      center: [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2],
      zoom: Math.min(4, Math.max(wide ? 1.6 : 0.6, Math.log2((wide ? 300 : 60) / Math.max(b[2] - b[0], b[3] - b[1], 1)))),
      padding: { right: wide ? 500 : 0 },
      duration: matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 900,
    });
  }
}

// Reading pages (a country's profile, or the methods) cover the globe or table; going back shows them as they were.
function showPage(kind) {
  page = kind;
  const back = () => showPage('');
  if (kind === 'profile') renderProfile($('page'), atlas, selected, back);
  if (kind === 'compare') {
    others = others.filter((k) => k !== selected);
    renderCompare($('page'), atlas, [selected, ...others], { find, onBack: back, onChange: ([first, ...rest]) => { others = rest; if (first !== selected) select(first); else showPage('compare'); } });
  }
  if (kind === 'modality') {
    renderModality($('page'), atlas, modality, {
      onBack: back,
      onPick: (m) => { modality = m; showPage('modality'); $('pick').focus(); },
      onCountry: (k) => { page = ''; $('page').hidden = true; select(k); },
    });
  }
  if (kind === 'methods') renderMethods($('page'), atlas, back);
  $('page').hidden = !kind;
  if (kind) { $('page').scrollTop = 0; $('page').focus({ preventScroll: true }); } else map?.resize();
  share();
}

function close() {
  $('panel').hidden = true;
  selected = null;
  document.body.classList.remove('open');
  map?.resize();
  $('search').value = '';
  share();
  if (!drawn) return;
  map.setFilter('selected', ['==', ['get', 'iso3'], '-']);
  map.easeTo({ padding: { right: 0 }, duration: 0 });
}

const searched = () => ['in', ['get', 'iso3'], ['literal', list.filter(([, c]) => layer.bin(c) === -2).map(([k]) => k)]];
const paint = () => ['match', ['get', 'iso3'], ...list.flatMap(([k, c]) => [k, colour(layer.bin(c))]), colour(-1)];

// Cells with at least one record of the country's own.
const entries = (c, dim) => Object.entries(c.cells ?? {}).filter(([k, x]) => k.startsWith(dim) && x.evidence.length && !x.shared).length;

const regions = [...new Set(list.map(([, c]) => c.region).filter(Boolean))].sort();
$('region').innerHTML = `<option value="">All</option>${regions.map((r) => `<option>${esc(r)}</option>`).join('')}`;
$('region').parentElement.hidden = !regions.length;
let sort = { by: 'name', down: false }; // by name until the reader asks, so the table never opens as a ranking

function fillTable() {
  // Overview columns always show; the chosen layer joins them, so the table matches the globe.
  const cols = [
    { id: 'name', label: 'Country' },
    ...[...(layer.overview ? [] : [layer]), ...layers.filter((l) => l.ready && l.overview)].map((l) => ({ ...l, sub: `as of ${l.asOf}` })),
    { id: 'made', label: 'Manufacturing entries', order: (c) => entries(c, 'modality') },
    { id: 'treated', label: 'Treatment entries, excluding EU-wide approvals', order: (c) => entries(c, 'treatment') },
  ];
  if (!cols.some((x) => x.id === sort.by)) sort = { by: 'name', down: false }; // a layer's column goes when another layer is chosen
  const by = cols.find((x) => x.id === sort.by);
  const blank = (c) => cols.every((x) => (x.bin ? x.bin(c) === -1 : !x.order?.(c)));
  const rows = list.filter(([, c]) => (!$('region').value || c.region === $('region').value) && !($('known').checked && blank(c)));
  if (by.order) rows.sort((a, b) => (sort.down ? -1 : 1) * (by.order(a[1]) - by.order(b[1]))); // equal values stay in name order
  else if (sort.down) rows.reverse();
  const arrow = (x) => (x !== by ? '↕' : sort.down ? '▼' : '▲');
  const state = (x) => (x !== by ? 'none' : sort.down ? 'descending' : 'ascending');
  const head = (x) => `<th scope="col" aria-sort="${state(x)}"><button data-sort="${esc(x.id)}">${esc(x.label)}<i aria-hidden="true">${arrow(x)}</i></button>${x.sub ? `<span>${esc(x.sub)}</span>` : ''}</th>`;
  const value = (x, c) => (x.text ? `<td>${x.text(c)}</td>` : `<td class="n">${x.order(c)}</td>`);
  $('rows').innerHTML = `<table><thead><tr>${cols.map(head).join('')}</tr></thead><tbody>${rows.map(([k, c]) => `<tr><td><button data-iso="${k}">${esc(c.name)}</button></td>${cols.slice(1).map((x) => value(x, c)).join('')}</tr>`).join('')}</tbody></table>`;
  $('shown').textContent = `Showing ${rows.length} of ${list.length} countries and territories.${['made', 'treated', 'coverage'].includes(sort.by) ? ' More entries can mean more searching, not more capability.' : ''}`;
}

function sortBy(id) {
  sort = { by: id, down: sort.by === id ? !sort.down : id !== 'name' }; // numbers and tiers start with the most
  fillTable();
  $('rows').querySelector(`[data-sort="${id}"]`).focus();
  share();
}

// The modality the current layer is about, if any.
const topic = () => (layer.item?.startsWith('modality/') ? layer.item.split('/')[1] : null);

function draw() {
  $('legend').innerHTML = `<h2>${layer.label}</h2><ul>${layer.legend.map(([b, t]) => `<li><i class="${b === -2 ? 'hatch' : ''}" style="background-color:${colour(b)}"></i>${t}</li>`).join('')}</ul><p class="date">Data as of ${esc(layer.asOf)}.</p><p>${layer.note}</p>${topic() ? '<button id="both">Research next to manufacturing</button>' : ''}`;
  $('both')?.addEventListener('click', () => { modality = topic(); showPage('modality'); });
  if (!$('table').hidden) fillTable();
  if (drawn) {
    map.setPaintProperty('land', 'fill-color', paint());
    map.setFilter('searched', searched());
  }
}

function showTable(on) {
  if (page) showPage('');
  $('table').hidden = !on;
  $('map').hidden = $('legend').hidden = on;
  $('view').textContent = on ? 'Globe' : 'Table';
  $('view').setAttribute('aria-pressed', on);
  if (on) fillTable();
  else map?.resize();
  share();
}

$('theme').onchange = (e) => choose(e.target.value, layer.item, layer.axis);
$('item').onchange = (e) => choose(layer.theme, e.target.value, layer.axis);
$('axis').onchange = (e) => choose(layer.theme, layer.item, e.target.value);
$('search').onchange = (e) => { const typed = e.target.value.trim(), k = find(typed); if (k) select(k); else $('miss').textContent = typed ? `No country matches “${typed}”. Try the full name.` : ''; };
$('view').onclick = () => showTable($('table').hidden);
$('rows').onclick = (e) => {
  const b = e.target.closest('button');
  if (b?.dataset.iso) select(b.dataset.iso);
  if (b?.dataset.sort) sortBy(b.dataset.sort);
};
$('region').onchange = $('known').onchange = () => { fillTable(); share(); };
addEventListener('keydown', (e) => e.key === 'Escape' && (page ? showPage('') : selected && close()));
$('about').onclick = () => showPage('methods');
if (regions.includes(asked.get('region'))) $('region').value = asked.get('region');
$('known').checked = asked.get('known') === '1';
if (asked.get('sort')) sort = { by: asked.get('sort').replace(/^-/, ''), down: asked.get('sort').startsWith('-') };
menus();
draw();

const start = (asked.get('country') ?? '').toUpperCase();

others = [...new Set((asked.get('with') ?? '').toUpperCase().split(','))].filter((k) => atlas.countries[k]).slice(0, MOST - 1);
const wanted = asked.get('view'); // read now, because choosing a country rewrites the address
const open = (iso3) => { select(iso3); if (['profile', 'compare'].includes(wanted)) showPage(wanted); };

// Diagonal stripes, so "searched, nothing found" does not rest on colour alone.
function stripes() {
  const n = 8, c = Object.assign(document.createElement('canvas'), { width: n, height: n }), g = c.getContext('2d');
  g.strokeStyle = HATCH;
  g.lineWidth = 2;
  for (const x of [-n, 0, n]) { g.moveTo(x, n); g.lineTo(x + n, 0); }
  g.stroke();
  return g.getImageData(0, 0, n, n);
}
try {
  map = new GlobeMap({
    container: 'map',
    style: {
      version: 8, projection: { type: 'globe' }, sources: { c: { type: 'geojson', data: shapes } },
      layers: [
        { id: 'sea', type: 'background', paint: { 'background-color': '#142530' } },
        { id: 'land', type: 'fill', source: 'c', paint: { 'fill-color': paint(), 'fill-antialias': false } },
        { id: 'searched', type: 'fill', source: 'c', filter: searched(), paint: { 'fill-pattern': 'stripes' } },
        { id: 'borders', type: 'line', source: 'c', paint: { 'line-color': '#0b1419', 'line-width': 0.7 } },
        { id: 'selected', type: 'line', source: 'c', filter: ['==', ['get', 'iso3'], '-'], paint: { 'line-color': '#f28c28', 'line-width': 3 } },
      ],
    },
    center: [30, 28], zoom: innerWidth > 720 ? 2.3 : 0.9, minZoom: 0.3, maxZoom: 6, attributionControl: false,
  });
  map.addControl(new NavigationControl({ showCompass: false }), 'top-left');
  map.on('styleimagemissing', (e) => e.id === 'stripes' && !map.hasImage('stripes') && map.addImage('stripes', stripes()));
  if (asked.get('view') === 'table') showTable(true);
  map.on('load', () => {
    drawn = true;
    draw(); // the layer may have changed while loading
    if (selected) turnTo(selected);
  });
  if (atlas.countries[start]) open(start);
  map.on('mousemove', 'land', (e) => {
    const p = e.features[0].properties, c = atlas.countries[p.iso3], tip = $('tip');
    map.getCanvas().style.cursor = c ? 'pointer' : '';
    tip.innerHTML = `<strong>${esc(p.name)}</strong><br>${c ? layer.text(c) : 'Not reported separately by the sources used'}`;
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
  $('view').hidden = true;
  if (atlas.countries[start]) open(start);
}
if (atlas.taxonomy.modalities[asked.get('modality')]) modality = asked.get('modality');
if (['methods', 'modality'].includes(wanted)) showPage(wanted);
