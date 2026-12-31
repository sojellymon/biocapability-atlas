// Finds a country from what people actually type: common names, ISO codes, no accents, or a clear start of a name.
const ALIASES = {
  GBR: 'uk|great britain|britain', USA: 'us|usa|america|united states of america', ARE: 'uae|emirates', SAU: 'ksa',
  TUR: 'turkey', CZE: 'czech republic', CIV: 'ivory coast', KOR: 'korea|republic of korea', PRK: 'dprk', NLD: 'holland',
  MMR: 'burma', SWZ: 'swaziland', MKD: 'macedonia', CPV: 'cabo verde', COD: 'drc|democratic republic of the congo',
  COG: 'congo', TLS: 'east timor', PSE: 'state of palestine', RUS: 'russian federation', VAT: 'holy see',
};
const plain = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

export function makeSearch(countries) {
  const exact = new Map();
  for (const [iso3, c] of Object.entries(countries)) {
    for (const n of [c.name, iso3, ...(ALIASES[iso3]?.split('|') ?? [])]) exact.set(plain(n), iso3);
  }
  return (typed) => {
    const q = plain(typed);
    if (!q) return null;
    if (exact.has(q)) return exact.get(q);
    const starts = new Set([...exact].filter(([n]) => q.length > 2 && n.startsWith(q)).map(([, k]) => k));
    return starts.size === 1 ? [...starts][0] : null;
  };
}
