import { day } from './panel.js';

// Each layer maps a country to a colour, a legend and a plain-words value.
// The lightest means most. Every step has at least 3:1 contrast with NONE.
const RAMP = ['#4a8ae0', '#8abcf5', '#dcebfd'];
const NONE = '#2b3b44';
export const HATCH = '#8fa3ad'; // stripes over NONE: searched, nothing found

function regulatory(c) {
  const has = (s) => c.regulatory.some((r) => r.status === s);
  return has('WLA') ? 2 : has('ML4') ? 1 : has('ML3') ? 0 : -1;
}

function byThirds(atlas, get) {
  const v = Object.values(atlas.countries).map(get).filter((x) => x != null).sort((a, b) => a - b);
  if (!v.length) return null;
  const cuts = [v[Math.floor(v.length / 3)], v[Math.floor((v.length * 2) / 3)]];
  return { cuts, bin: (x) => (x == null ? -1 : x < cuts[0] ? 0 : x < cuts[1] ? 1 : 2), max: v.at(-1) };
}

function numeric(atlas, id, label, get, unit, note, empty, asOf) {
  const t = byThirds(atlas, get);
  const f = (n) => n.toLocaleString('en-GB');
  return {
    id, label, asOf, ready: !!t,
    bin: (c) => (t ? t.bin(get(c)) : -1),
    text: (c) => (get(c) == null ? empty : `${f(get(c))} ${unit}`),
    legend: t && [[2, `${f(t.cuts[1])} to ${f(t.max)}`], [1, `${f(t.cuts[0])} to ${f(t.cuts[1] - 1)}`], [0, `Under ${f(t.cuts[0])}`], [-1, empty]],
    note,
  };
}

// One layer per modality and therapeutic area with matched trials.
function research(atlas) {
  const { activity_bands: bands, modalities, areas } = atlas.taxonomy;
  const range = (i) => (bands[i + 1] ? `${bands[i].from} to ${bands[i + 1].from - 1}` : `${bands[i].from} or more`);
  return [['modality', modalities, 'Research activity by modality'], ['treatment', areas, 'Research activity by therapeutic area']].flatMap(([dim, items, group]) =>
    Object.entries(items).map(([item, { label }]) => {
      const get = (c) => c.activity?.[`${dim}/${item}`];
      return {
        id: `research/${dim}/${item}`, label: `${label}: research activity`, option: label, group,
        asOf: day(atlas.sources.ctgov?.data_as_of), ready: Object.values(atlas.countries).some(get),
        bin: (c) => get(c)?.band ?? -1,
        text: (c) => (get(c) ? `${bands[get(c).band].label}: ${get(c).trials.toLocaleString('en-GB')} open trial${get(c).trials === 1 ? '' : 's'}` : 'None listed'),
        legend: [...[2, 1, 0].map((b) => [b, `${bands[b].label}: ${range(b)} open trials`]), [-1, 'None listed']],
        note: 'Drug and biologic trials with a site in the country, tagged by keyword. An indicative picture of clinical research, not of manufacturing or access to treatment. ClinicalTrials.gov only, which leans towards the US.',
      };
    })).filter((l) => l.ready);
}

// One layer per cell that has been looked at anywhere. Axes stay separate: approved says nothing about deliverable.
function evidence(atlas) {
  const { tiers, modalities, areas, modality_axes: ma, treatment_axes: ta } = atlas.taxonomy;
  const bins = { T1: 2, T2: 1, T3: 0, T0: -2, NA: -1 };
  const keys = [...new Set(Object.values(atlas.countries).flatMap((c) => Object.keys(c.cells ?? {})))].sort();
  return keys.map((key) => {
    const [dim, item, axis] = key.split('/');
    const name = `${(dim === 'modality' ? modalities : areas)[item].label}, ${(dim === 'modality' ? ma : ta)[axis]}`;
    const shared = Object.values(atlas.countries).some((c) => c.cells?.[key]?.shared);
    const tier = (c) => c.cells?.[key]?.tier ?? 'NA';
    return {
      id: `evidence/${key}`, label: `${name}: evidence`, option: name, group: dim === 'modality' ? 'Manufacturing evidence' : 'Treatment evidence', asOf: recordDates(atlas, key), ready: true,
      bin: (c) => bins[tier(c)], text: (c) => `${tiers[tier(c)].label}${c.cells?.[key]?.shared ? ', EU-wide approval' : ''}`,
      legend: Object.keys(bins).map((t) => [bins[t], tiers[t].label]),
      note: `Tiers come from the type, age and number of records. Open a country to read them.${shared ? ' The 30 EU and EEA countries share one approval system, so they show the same result. Other regulators are mostly not covered yet.' : ''}`,
    };
  });
}

// Dates of the records behind one evidence layer.
function recordDates(atlas, key) {
  const d = Object.values(atlas.countries).flatMap((c) => c.cells?.[key]?.evidence ?? []).map((e) => e.record_date).filter(Boolean).sort();
  return !d.length ? 'no dated records' : d[0] === d.at(-1) ? day(d[0]) : `${day(d[0])} to ${day(d.at(-1))}, by record`;
}

export function makeLayers(atlas) {
  const asOf = (id) => day(atlas.sources[id]?.data_as_of) || 'not loaded';
  const words = { 2: 'WHO-Listed Authority', 1: 'WHO maturity level 4', 0: 'WHO maturity level 3', '-1': 'On neither WHO list' };
  return [
    {
      id: 'regulatory', label: 'Regulatory standing', ready: true,
      asOf: `${asOf('who_wla')} (WHO-Listed Authorities), ${asOf('who_ml')} (maturity levels)`,
      bin: regulatory, text: (c) => words[regulatory(c)],
      legend: [2, 1, 0, -1].map((b) => [b, words[b]]),
      note: 'Shows the first match, top to bottom. The two lists use separate frameworks, and absence from both is not a finding of weakness.',
    },
    numeric(atlas, 'trials', 'Open drug and biologic trials', (c) => c.trials?.total || null, 'open trials',
      'Trials testing a drug, biologic, gene therapy or combination product. Countries split into three equal groups. ClinicalTrials.gov only, which leans towards the US.', 'None listed', asOf('ctgov')),
    numeric(atlas, 'uhc', 'Health service coverage', (c) => c.uhc?.value ?? null, 'out of 100',
      'WHO index of essential services. Context, not biotech capability.', 'No figure', asOf('who_uhc')),
    numeric(atlas, 'decrs', 'US-registered manufacturing sites', (c) => c.decrs?.sites ?? null, 'registered site(s)',
      'Sites registered with FDA to supply the US. Shows no modality and is not FDA approval. Sites serving only other markets are not counted.', 'None listed', asOf('fda_decrs')),
    ...evidence(atlas),
    ...research(atlas),
  ];
}

export const colour = (bin) => (bin < 0 ? NONE : RAMP[bin]);
