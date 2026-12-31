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

// Modalities and disease areas by the names people type. Anything else goes through the pipeline's own tag rules (index/topics.json).
const TOPICS = {
  'modality/sm_api': 'api|apis|active ingredient|active pharmaceutical ingredient|small molecule|small molecules', 'modality/sm_dp': 'tablets|tablet|capsules|generics|oral solids',
  'modality/peptide': 'glp 1', 'modality/oligo': 'oligos|oligo|aso|rnai',
  'modality/mab_mamm': 'mabs|mab|antibodies|antibody|biologics|biosimilars|biosimilar|recombinant proteins|cho', 'modality/protein_micro': 'insulin|microbial|e coli|growth hormone',
  'modality/adc': 'adc|adcs', 'modality/vaccine': 'vaccines|vaccine', 'modality/mrna': 'mrna|lnp', 'modality/vector': 'viral vectors|vectors|aav|lentivirus',
  'modality/cell_auto': 'car t|cell therapy|cell therapies', 'modality/cell_allo': 'allogeneic', 'modality/gene': 'gene therapy|crispr|gene editing',
  'modality/radio': 'radiopharma|radioligands|pet tracers', 'modality/plasma': 'plasma|blood products|albumin', 'modality/fillfinish': 'fill finish|sterile|aseptic|injectables',
  'treatment/haem_onc': 'blood cancer|leukaemia|lymphoma', 'treatment/solid_onc': 'cancer|oncology|tumours|tumors', 'treatment/infect': 'infection|infections|infectious diseases',
  'treatment/cardio': 'heart disease', 'treatment/metabolic': 'diabetes|obesity|endocrine', 'treatment/neuro': 'neuroscience|cns', 'treatment/mental': 'psychiatry',
  'treatment/immuno': 'immunology|inflammation|autoimmune', 'treatment/rare': 'rare disease|rare diseases', 'treatment/ophth': 'eye disease', 'treatment/renal': 'kidney disease',
  'treatment/maternal': 'pregnancy', 'treatment/gastro': 'liver disease',
};

// Companies named as makers, by the start of a word in the name. Gives [name, countries] pairs.
export function makeCompanies(loadNames) {
  return async (typed) => {
    const q = plain(typed);
    if (q.length < 3) return [];
    const all = Object.entries(await loadNames()).map(([name, places]) => ({ name, places, key: plain(name) }));
    const exact = all.filter((x) => x.key === q);
    return (exact.length ? exact : all.filter((x) => ` ${x.key}`.includes(` ${q}`))).map((x) => [x.name, x.places]);
  };
}

export function makeTopics(tax, loadRules) {
  const exact = new Map();
  for (const [dim, items] of [['modality', tax.modalities], ['treatment', tax.areas]]) {
    for (const [k, v] of Object.entries(items)) for (const n of [v.label, ...(TOPICS[`${dim}/${k}`]?.split('|') ?? [])]) exact.set(plain(n), `${dim}/${k}`);
  }
  return async (typed) => {
    const q = plain(typed);
    if (!q) return null;
    if (exact.has(q)) return exact.get(q);
    const rules = await loadRules();
    return Object.keys(rules).find((k) => new RegExp(rules[k], 'i').test(typed)) ?? null;
  };
}
