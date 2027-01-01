// One-off: builds the country list and boundaries from Natural Earth (via world-atlas).
// Re-run only when world-atlas is upgraded: npm run geo
import fs from 'node:fs';
import { createRequire } from 'node:module';
import { feature } from 'topojson-client';
const require = createRequire(import.meta.url);
const iso = require('i18n-iso-countries');
iso.registerLocale(require('i18n-iso-countries/langs/en.json'));
const NAMES = { GBR: 'United Kingdom', USA: 'United States', KOR: 'South Korea', PRK: 'North Korea', RUS: 'Russia',
  TUR: 'Türkiye', TWN: 'Taiwan', PSE: 'Palestine', IRN: 'Iran', SYR: 'Syria', VNM: 'Vietnam', LAO: 'Laos', MDA: 'Moldova',
  TZA: 'Tanzania', VEN: 'Venezuela', BOL: 'Bolivia', COD: 'DR Congo', COG: 'Republic of the Congo', CIV: "Côte d'Ivoire",
  CHN: 'China', HKG: 'Hong Kong', MAC: 'Macao', BRN: 'Brunei', FSM: 'Micronesia', MKD: 'North Macedonia', CZE: 'Czechia',
  SWZ: 'Eswatini', LBY: 'Libya', GMB: 'Gambia', VAT: 'Vatican City', ESH: 'Western Sahara', XKX: 'Kosovo' };
const topo = JSON.parse(fs.readFileSync(require.resolve('world-atlas/countries-50m.json')));
// Drops points that move a border by less than TOLERANCE degrees (about 1.8 pixels at the closest zoom). Working on the
// shared arcs keeps neighbours' borders identical. Short arcs stay whole, so small islands keep their shape.
const TOLERANCE = 0.02;
const thin = (pts) => {
  if (pts.length < 10) return pts;
  const keep = new Set([0, pts.length - 1]), todo = [[0, pts.length - 1]];
  while (todo.length) {
    const [a, b] = todo.pop(), [ax, ay] = pts[a], dx = pts[b][0] - ax, dy = pts[b][1] - ay, len = Math.hypot(dx, dy);
    let far = 0, at = 0;
    for (let i = a + 1; i < b; i++) {
      const [x, y] = pts[i], d = len ? Math.abs(dy * (x - ax) - dx * (y - ay)) / len : Math.hypot(x - ax, y - ay);
      if (d > far) { far = d; at = i; }
    }
    if (far > TOLERANCE) { keep.add(at); todo.push([a, at], [at, b]); }
  }
  return keep.size < 5 ? pts : pts.filter((_, i) => keep.has(i));
};
const { scale, translate } = topo.transform;
topo.arcs = topo.arcs.map((arc) => { let x = 0, y = 0; return thin(arc.map(([dx, dy]) => [(x += dx) * scale[0] + translate[0], (y += dy) * scale[1] + translate[1]])); });
delete topo.transform; // the arcs now hold real coordinates
const fc = feature(topo, topo.objects.countries);
const round = (c) => typeof c[0] === 'number' ? c.map((n) => Math.round(n * 100) / 100) : c.map(round);
// world-atlas joins shapes across the antimeridian; MapLibre needs continuous longitudes.
const unwrap = (ring) => {
  const out = [ring[0].slice()];
  for (let i = 1; i < ring.length; i++) {
    let [x, y] = ring[i];
    const prev = out[i - 1][0];
    while (x - prev > 180) x -= 360;
    while (prev - x > 180) x += 360;
    out.push([x, y]);
  }
  const first = out[0], last = out.at(-1);
  if (Math.abs(last[0] - first[0]) > 180) out.push([last[0], -90], [first[0], -90], first.slice()); // encloses the South Pole
  return out;
};
for (const f of fc.features) {
  const a3 = f.properties.name === 'Kosovo' ? 'XKX' : f.id ? iso.numericToAlpha3(f.id) : null;
  f.properties = { iso3: a3 ?? '', name: NAMES[a3] ?? (a3 && iso.getName(a3, 'en')) ?? f.properties.name };
  delete f.id;
  const g = f.geometry;
  g.coordinates = g.type === 'Polygon' ? g.coordinates.map(unwrap) : g.coordinates.map((p) => p.map(unwrap));
  f.geometry.coordinates = round(f.geometry.coordinates);
}
fs.writeFileSync('public/data/shapes.json', JSON.stringify(fc));
const rows = Object.values(iso.getAlpha3Codes()).map((a2) => iso.alpha2ToAlpha3(a2)).filter((a3) => a3 !== 'XKK').concat('XKX');
const seen = [...new Set(rows)].map((a) => [a, NAMES[a] ?? iso.getName(a, 'en')]).sort((x, y) => x[0].localeCompare(y[0]));
fs.writeFileSync('../data/curated/countries.csv', 'iso3,name\n' + seen.map(([a, n]) => `${a},"${n}"`).join('\n') + '\n');
console.log(fc.features.length, 'shapes;', seen.length, 'countries; unmatched:', fc.features.filter((f) => !f.properties.iso3).map((f) => f.properties.name).join(', '));
