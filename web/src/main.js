import '@fontsource/ibm-plex-sans/400.css';
import '@fontsource/ibm-plex-sans/500.css';
import '@fontsource/ibm-plex-sans/600.css';
import '@fontsource/ibm-plex-mono/400.css';
import 'maplibre-gl/dist/maplibre-gl.css';
import './style.css';
import { Map as GlobeMap, NavigationControl, setWorkerUrl } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { colour, HATCH, makeLayers } from './layers.js';
import { day, esc, renderPanel } from './panel.js';
import { makeSearch } from './search.js';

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
let drawn = false; // the globe accepts changes only once it has loaded

const option = (l) => `<option value="${l.id}" ${l.ready ? '' : 'disabled'}>${esc(l.option ?? l.label)}${l.ready ? '' : ' (after first refresh)'}</option>`;
const groups = [...new Set(layers.map((l) => l.group ?? 'Overview'))];
$('layer').innerHTML = groups.map((g) => `<optgroup label="${g}">${layers.filter((l) => (l.group ?? 'Overview') === g).map(option).join('')}</optgroup>`).join('');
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
  if (!$('table').hidden && map) p.set('view', 'table');
  history.replaceState(null, '', `${location.pathname}${location.search}${p.size ? `#${p}` : ''}`);
}

function select(iso3) {
  selected = iso3;
  $('miss').textContent = '';
  renderPanel($('panel'), atlas, iso3, close);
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

function draw() {
  $('legend').innerHTML = `<h2>${layer.label}</h2><ul>${layer.legend.map(([b, t]) => `<li><i class="${b === -2 ? 'hatch' : ''}" style="background-color:${colour(b)}"></i>${t}</li>`).join('')}</ul><p class="date">Data as of ${esc(layer.asOf)}.</p><p>${layer.note}</p>`;
  // Overview columns always show; the chosen arena joins them, so the table matches the globe.
  const cols = [...(layer.group ? [layer] : []), ...layers.filter((l) => l.ready && !l.group)];
  $('table').innerHTML = `<table><thead><tr><th scope="col">Country</th>${cols.map((l) => `<th scope="col">${esc(l.label)}<span>as of ${esc(l.asOf)}</span></th>`).join('')}<th scope="col">Manufacturing entries</th><th scope="col">Treatment entries, excluding EU-wide approvals</th></tr></thead><tbody>${list.map(([k, c]) => `<tr><td><button data-iso="${k}">${esc(c.name)}</button></td>${cols.map((l) => `<td>${l.text(c)}</td>`).join('')}<td class="n">${entries(c, 'modality')}</td><td class="n">${entries(c, 'treatment')}</td></tr>`).join('')}</tbody></table>`;
  if (drawn) {
    map.setPaintProperty('land', 'fill-color', paint());
    map.setFilter('searched', searched());
  }
}

function showTable(on) {
  $('table').hidden = !on;
  $('map').hidden = $('legend').hidden = on;
  $('view').textContent = on ? 'Globe' : 'Table';
  $('view').setAttribute('aria-pressed', on);
  if (!on) map?.resize();
  share();
}

$('layer').onchange = (e) => { layer = layers.find((l) => l.id === e.target.value); draw(); share(); };
$('search').onchange = (e) => { const typed = e.target.value.trim(), k = find(typed); if (k) select(k); else $('miss').textContent = typed ? `No country matches “${typed}”. Try the full name.` : ''; };
$('view').onclick = () => showTable($('table').hidden);
$('table').onclick = (e) => e.target.dataset.iso && select(e.target.dataset.iso);
addEventListener('keydown', (e) => e.key === 'Escape' && selected && close());
$('layer').value = layer.id;
draw();

const start = (asked.get('country') ?? '').toUpperCase();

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
  if (atlas.countries[start]) select(start);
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
  if (atlas.countries[start]) select(start);
}
