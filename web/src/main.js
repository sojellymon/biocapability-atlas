import '@fontsource/ibm-plex-sans/400.css';
import '@fontsource/ibm-plex-sans/500.css';
import '@fontsource/ibm-plex-sans/600.css';
import '@fontsource/ibm-plex-mono/400.css';
import 'maplibre-gl/dist/maplibre-gl.css';
import './style.css';
import { Map as GlobeMap, NavigationControl, setWorkerUrl } from 'maplibre-gl';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';
import { colour, makeLayers } from './layers.js';
import { day, esc, renderPanel } from './panel.js';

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
const byName = new Map(list.map(([k, c]) => [c.name.toLowerCase(), k]));
let layer = layers[0];
let map = null;
let selected = null;

const option = (l) => `<option value="${l.id}" ${l.ready ? '' : 'disabled'}>${esc(l.option ?? l.label)}${l.ready ? '' : ' (after first refresh)'}</option>`;
const groups = [...new Set(layers.map((l) => l.group ?? 'Overview'))];
$('layer').innerHTML = groups.map((g) => `<optgroup label="${g}">${layers.filter((l) => (l.group ?? 'Overview') === g).map(option).join('')}</optgroup>`).join('');
$('names').innerHTML = list.map(([, c]) => `<option value="${esc(c.name)}">`).join('');
const dates = Object.values(atlas.sources).map((s) => s.data_as_of).filter((d) => /^\d{4}/.test(d)).sort();
$('asof').textContent = `Data as of ${day(dates[0])} to ${day(dates.at(-1))}, depending on source. Site built ${day(atlas.built_at.slice(0, 10))}.`;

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

function select(iso3) {
  selected = iso3;
  renderPanel($('panel'), atlas, iso3, close);
  document.body.classList.add('open');
  map?.resize();
  $('panel').focus({ preventScroll: true });
  $('search').value = atlas.countries[iso3].name;
  history.replaceState(null, '', `#${iso3}`);
  const b = bounds(iso3);
  if (map && b) {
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
  history.replaceState(null, '', location.pathname);
  map?.setFilter('selected', ['==', ['get', 'iso3'], '-']);
  map?.easeTo({ padding: { right: 0 }, duration: 0 });
}

const paint = () => ['match', ['get', 'iso3'], ...list.flatMap(([k, c]) => [k, colour(layer.bin(c))]), colour(-1)];

// Cells with at least one record of the country's own.
const entries = (c, dim) => Object.entries(c.cells ?? {}).filter(([k, x]) => k.startsWith(dim) && x.evidence.length && !x.shared).length;

function draw() {
  $('legend').innerHTML = `<h2>${layer.label}</h2><ul>${layer.legend.map(([b, t]) => `<li><i style="background:${colour(b)}"></i>${t}</li>`).join('')}</ul><p>${layer.note}</p>`;
  // Overview columns always show; the chosen arena joins them, so the table matches the globe.
  const cols = [...(layer.group ? [layer] : []), ...layers.filter((l) => l.ready && !l.group)];
  $('table').innerHTML = `<table><thead><tr><th scope="col">Country</th>${cols.map((l) => `<th scope="col">${esc(l.label)}</th>`).join('')}<th scope="col">Manufacturing entries</th><th scope="col">Treatment entries, excluding EU-wide approvals</th></tr></thead><tbody>${list.map(([k, c]) => `<tr><td><button data-iso="${k}">${esc(c.name)}</button></td>${cols.map((l) => `<td>${l.text(c)}</td>`).join('')}<td class="n">${entries(c, 'modality')}</td><td class="n">${entries(c, 'treatment')}</td></tr>`).join('')}</tbody></table>`;
  if (map?.getLayer('land')) map.setPaintProperty('land', 'fill-color', paint());
}

function showTable(on) {
  $('table').hidden = !on;
  $('map').hidden = $('legend').hidden = on;
  $('view').textContent = on ? 'Globe' : 'Table';
  $('view').setAttribute('aria-pressed', on);
  if (!on) map?.resize();
}

$('layer').onchange = (e) => { layer = layers.find((l) => l.id === e.target.value); draw(); };
$('search').onchange = (e) => { const k = byName.get(e.target.value.trim().toLowerCase()); if (k) select(k); };
$('view').onclick = () => showTable($('table').hidden);
$('table').onclick = (e) => e.target.dataset.iso && select(e.target.dataset.iso);
addEventListener('keydown', (e) => e.key === 'Escape' && selected && close());
draw();

const start = location.hash.slice(1).toUpperCase();
try {
  map = new GlobeMap({
    container: 'map',
    style: {
      version: 8, projection: { type: 'globe' }, sources: { c: { type: 'geojson', data: shapes } },
      layers: [
        { id: 'sea', type: 'background', paint: { 'background-color': '#142530' } },
        { id: 'land', type: 'fill', source: 'c', paint: { 'fill-color': paint(), 'fill-antialias': false } },
        { id: 'borders', type: 'line', source: 'c', paint: { 'line-color': '#0b1419', 'line-width': 0.7 } },
        { id: 'selected', type: 'line', source: 'c', filter: ['==', ['get', 'iso3'], '-'], paint: { 'line-color': '#fff', 'line-width': 2 } },
      ],
    },
    center: [30, 28], zoom: innerWidth > 720 ? 2.3 : 0.9, minZoom: 0.3, maxZoom: 6, attributionControl: false,
  });
  map.addControl(new NavigationControl({ showCompass: false }), 'top-left');
  map.on('load', () => atlas.countries[start] && select(start));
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
