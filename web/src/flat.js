// Small flat maps of the whole world, for pages where the globe would hide half of it. Equal Earth projection, so areas compare fairly.
// The colours and words come from the caller, which also says the same in text beside the map.
import { colour, PAPER, SPOT } from './layers.js';

const MIDDLE = 11; // the meridian at the centre, so the map's edge falls in the Bering Strait and splits no large country
const rad = Math.PI / 180, W = 1000, SCALE = W / 4.99, H = 494, TOP = 1.3; // cut off below South America: Antarctica carries no data
const TINY = 6; // square pixels
const EMPTY = '#e2d3c0', EDGE = '#fbf6ef';
function project([lon, lat]) {
  const t = Math.asin((Math.sqrt(3) / 2) * Math.sin(lat * rad)), a = t * t, b = a * a * a;
  const x = ((lon - MIDDLE) * rad * Math.cos(t)) / ((Math.sqrt(3) / 2) * (1.340264 - 0.243318 * a + b * (0.006251 + 0.034164 * a)));
  return [W / 2 + x * SCALE, (TOP - t * (1.340264 - 0.081106 * a + b * (0.000893 + 0.003796 * a))) * SCALE];
}

let land = null; // one path for each country, worked out once, when the first flat map is drawn
function trace(shapes) {
  const found = new Map(); // a few countries have outlying islands as a shape of their own
  for (const f of shapes.features) if (f.properties.iso3 && f.properties.iso3 !== 'ATA') found.set(f.properties.iso3, outline(f, found.get(f.properties.iso3)));
  return [...found.values()];
}
function outline(f, before) {
  const path = before?.path ?? new Path2D(), g = f.geometry;
  let main = before ?? null;
  for (const [ring] of g.type === 'Polygon' ? [g.coordinates] : g.coordinates) {
    // A piece wholly past the map's edge moves to the other side.
    const mean = ring.reduce((s, p) => s + p[0], 0) / ring.length, turn = mean < MIDDLE - 180 ? 360 : mean > MIDDLE + 180 ? -360 : 0;
    const pts = ring.map(([x, y]) => project([x + turn, y]));
    pts.forEach(([x, y], i) => (i ? path.lineTo(x, y) : path.moveTo(x, y)));
    path.closePath();
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]), box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
    const area = (box[2] - box[0]) * (box[3] - box[1]);
    if (!main || area > main.area) main = { area, name: f.properties.name, x: (box[0] + box[2]) / 2, y: (box[1] + box[3]) / 2 };
  }
  return { ...main, iso3: f.properties.iso3, path };
}

// Dots for "searched, nothing found" and stripes for a provisional band, as on the globe.
function pattern(c, kind, ratio) {
  const n = 6 * ratio, tile = Object.assign(document.createElement('canvas'), { width: n, height: n }), g = tile.getContext('2d');
  if (kind === 'spots') { g.fillStyle = SPOT; g.beginPath(); g.arc(n / 2, n / 2, ratio * 0.8, 0, 7); g.fill(); }
  else { g.strokeStyle = PAPER; g.lineWidth = 1.5 * ratio; for (const x of [-n, 0, n]) { g.moveTo(x, n); g.lineTo(x + n, 0); } g.stroke(); }
  const fill = c.createPattern(tile, 'repeat');
  fill.setTransform(c.getTransform().inverse());
  return fill;
}

// `fill` gives a country's colour, or nothing for no data. `over` names a pattern on top, `say` the words the pointer reads out.
export function flatMap(canvas, shapes, { fill, over = () => null, say, mark, onPick }) {
  land ??= trace(shapes);
  const paint = (canvas, wide, ratio) => {
    canvas.width = Math.round(wide * ratio);
    canvas.height = Math.round((canvas.width * H) / W);
    const c = canvas.getContext('2d'), px = W / wide; // one screen pixel in the map's units
    c.setTransform(canvas.width / W, 0, 0, canvas.width / W, 0, 0);
    const patterns = {};
    c.lineWidth = 0.5 * px;
    c.strokeStyle = EDGE;
    for (const x of land) {
      c.fillStyle = fill(x.iso3) ?? EMPTY;
      c.fill(x.path);
      const kind = over(x.iso3);
      if (kind) { c.fillStyle = patterns[kind] ??= pattern(c, kind, ratio); c.fill(x.path); }
      c.stroke(x.path);
    }
    // A country too small to see at this size gets a dot, or Singapore and Malta would vanish.
    for (const x of land) {
      if (!fill(x.iso3) || x.area > TINY * px * px) continue;
      c.beginPath(); c.arc(x.x, x.y, 2.4 * px, 0, 7); c.fillStyle = fill(x.iso3); c.fill(); c.stroke();
    }
    const here = mark && land.find((x) => x.iso3 === mark);
    if (here) {
      c.strokeStyle = '#b00518';
      c.lineWidth = 1.8 * px;
      c.stroke(here.path);
      if (here.area < 200 * px * px) { c.beginPath(); c.arc(here.x, here.y, 9 * px, 0, 7); c.stroke(); }
    }
  };
  const draw = () => canvas.clientWidth && paint(canvas, canvas.clientWidth, devicePixelRatio || 1);
  canvas.again = (wide, ratio) => { const copy = document.createElement('canvas'); paint(copy, wide, ratio); return copy; }; // for saving as a picture
  const at = (e) => {
    const r = canvas.getBoundingClientRect(), x = ((e.clientX - r.left) * W) / r.width, y = ((e.clientY - r.top) * W) / r.width, px = W / r.width;
    const c = canvas.getContext('2d');
    const small = land.find((k) => k.area <= TINY * px * px && fill(k.iso3) && Math.hypot(k.x - x, k.y - y) < 5 * px);
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0);
    const found = small ?? land.find((k) => c.isPointInPath(k.path, x, y));
    c.restore();
    return found;
  };
  // Runs before the page's own shared hover box, which reads data-t.
  if (say) canvas.onpointermove = canvas.onpointerdown = (e) => { const k = at(e); if (k) canvas.dataset.t = `${k.name}: ${say(k.iso3)}`; else delete canvas.dataset.t; canvas.style.cursor = k && onPick ? 'pointer' : ''; };
  if (onPick) canvas.onclick = (e) => { const k = at(e); if (k) onPick(k.iso3); };
  new ResizeObserver(draw).observe(canvas);
}

// The key under a flat map: a colour and a word for each step.
export const flatKey = (steps) => `<ul class="flatkey">${steps.map(([fill, label, cls = '']) => `<li><i class="${cls}" style="background-color:${fill ?? EMPTY}"></i>${label}</li>`).join('')}</ul>`;

// A company's or medicine's countries, from the same layer as the globe.
export const placesMap = (layer) => `<canvas class="flat" role="img" aria-label="World map of the countries named below"></canvas>${flatKey(layer.legend.map(([b, label]) => [b < 0 ? null : colour(b, layer.ramp), label]))}`;
export function drawPlaces(el, atlas, shapes, layer, onPick) {
  const at = (k) => (atlas.countries[k] ? layer.bin(atlas.countries[k]) : -1);
  flatMap(el.querySelector('.flat'), shapes, { fill: (k) => (at(k) < 0 ? null : colour(at(k), layer.ramp)), say: (k) => (atlas.countries[k] ? layer.text(atlas.countries[k]) : 'Not reported separately'), onPick: (k) => atlas.countries[k] && onPick(k) });
}
