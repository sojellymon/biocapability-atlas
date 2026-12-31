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
fs.writeFileSync('public/data/countries.geojson', JSON.stringify(fc));
const rows = Object.values(iso.getAlpha3Codes()).map((a2) => iso.alpha2ToAlpha3(a2)).filter((a3) => a3 !== 'XKK').concat('XKX');
const seen = [...new Set(rows)].map((a) => [a, NAMES[a] ?? iso.getName(a, 'en')]).sort((x, y) => x[0].localeCompare(y[0]));
fs.writeFileSync('../data/curated/countries.csv', 'iso3,name\n' + seen.map(([a, n]) => `${a},"${n}"`).join('\n') + '\n');
console.log(fc.features.length, 'shapes;', seen.length, 'countries; unmatched:', fc.features.filter((f) => !f.properties.iso3).map((f) => f.properties.name).join(', '));
