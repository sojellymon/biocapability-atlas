import { STAGES } from './records.js';
import { day, esc } from './text.js';
import { WAYS, WIDTHS } from './trade.js';

// Each layer maps a country to a colour, a legend, a plain-words value and a sort key for the table (`order`).
// The darkest means most. Steps are evenly spaced to the eye, also with red-green colour blindness. All stand apart from NONE.
const RAMP = ['#8bb54e', '#377a39', '#0a3d23'];
const BANDS = ['#adc04f', '#70a240', '#3d813a', '#1c5f31', '#0a3d23']; // five overview bands; each has a label in the legend, sidebar and table
export const OVERVIEW = ['ctgov', 'openalex', 'fda_decrs', 'wb_population', 'who_wla', 'who_ml', 'who_uhc']; // plus the site's own records
const NONE = '#e2d3c0';
export const HATCH = '#8a7f74'; // stripes over NONE: searched, nothing found

function regulatory(c) {
  const has = (s) => c.regulatory.some((r) => r.status === s);
  return has('WLA') ? 3 : has('ML4') ? 2 : has('ML3') ? 1 : c.transitional ? 0 : -1;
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
    bin: (c) => (t ? t.bin(get(c)) : -1), order: (c) => get(c) ?? 0,
    text: (c) => (get(c) == null ? empty : `${f(get(c))} ${get(c) === 1 ? unit.replace(/s$/, '') : unit}`),
    legend: t && [[2, `${f(t.cuts[1])} to ${f(t.max)}`], [1, `${f(t.cuts[0])} to ${f(t.cuts[1] - 1)}`], [0, `Under ${f(t.cuts[0])}`], [-1, empty]],
    note,
  };
}

// Trials for one modality or therapeutic area.
function research(atlas) {
  const { activity_bands: bands, modalities, areas } = atlas.taxonomy;
  const range = (i) => (bands[i + 1] ? `${bands[i].from} to ${bands[i + 1].from - 1}` : `${bands[i].from} or more`);
  return [['modality', modalities, 'By modality'], ['treatment', areas, 'By therapeutic area']].flatMap(([dim, items, group]) =>
    Object.entries(items).map(([item, { label }]) => {
      const get = (c) => c.activity?.[`${dim}/${item}`];
      return {
        id: `research/${dim}/${item}`, theme: 'trials', item: `${dim}/${item}`, itemLabel: label, group, label: `${label}: open trials`,
        asOf: day(atlas.sources.ctgov?.data_as_of), ready: Object.values(atlas.countries).some(get),
        bin: (c) => get(c)?.band ?? -1, order: (c) => get(c)?.trials ?? 0,
        text: (c) => (get(c) ? `${bands[get(c).band].label}: ${get(c).trials.toLocaleString('en-GB')} open trial${get(c).trials === 1 ? '' : 's'}` : 'None listed'),
        legend: [...[2, 1, 0].map((b) => [b, `${bands[b].label}: ${range(b)} open trials`]), [-1, 'None listed']],
        note: 'Drug and biologic trials with a site in the country, tagged by keyword. An indicative picture of clinical research, not of manufacturing or access to treatment. ClinicalTrials.gov only, which leans towards the US.',
      };
    })).filter((l) => l.ready);
}

// Evidence for one modality or area. Treatment axes stay separate: approved says nothing about deliverable.
// A modality also gets "any stage", the highest tier across its four stages.
const ORDER = ['T1', 'T2', 'T3', 'T0'];
function evidence(atlas) {
  const { tiers, modalities, areas, modality_axes: ma, treatment_axes: ta } = atlas.taxonomy;
  const bins = { T1: 2, T2: 1, T3: 0, T0: -2, NA: -1 };
  const countries = Object.values(atlas.countries);
  const keys = [...new Set(countries.flatMap((c) => Object.keys(c.cells ?? {})))];
  return [['modality', 'manufacturing', modalities, ma], ['treatment', 'treatment', areas, ta]].flatMap(([dim, theme, items, axes]) =>
    Object.keys(items).flatMap((item) => {
      const used = Object.keys(axes).filter((a) => keys.includes(`${dim}/${item}/${a}`));
      if (!used.length) return [];
      return [...(dim === 'modality' ? ['any'] : []), ...used].map((axis) => {
        const mine = axis === 'any' ? used.map((a) => `${dim}/${item}/${a}`) : [`${dim}/${item}/${axis}`];
        const best = (c) => ORDER.map((t) => mine.filter((k) => c.cells?.[k]?.tier === t)).find((k) => k.length) ?? [];
        const tier = (c) => c.cells?.[best(c)[0]]?.tier ?? 'NA';
        const shared = countries.some((c) => mine.some((k) => c.cells?.[k]?.shared));
        const axisLabel = axis === 'any' ? 'Any stage' : axes[axis];
        return {
          id: `evidence/${dim}/${item}/${axis}`, theme, item: `${dim}/${item}`, itemLabel: items[item].label, axis, axisLabel,
          label: `${items[item].label}, ${axisLabel.toLowerCase().replace(/\b(ds|dp)\b/g, (x) => x.toUpperCase())}: evidence`,
          asOf: recordDates(countries, mine), ready: true,
          reach: countries.filter((c) => mine.some((k) => c.cells?.[k]?.records && !c.cells[k].shared)).length, // countries with their own records
          bin: (c) => bins[tier(c)], order: (c) => ['NA', 'T0', 'T3', 'T2', 'T1'].indexOf(tier(c)),
          text: (c) => `${tiers[tier(c)].label}${axis === 'any' && best(c).length ? ` (${best(c).map((k) => axes[k.split('/')[2]]).join(', ')})` : ''}${c.cells?.[mine[0]]?.shared ? ', EU-wide approval' : ''}`,
          legend: Object.keys(bins).map((t) => [bins[t], tiers[t].label]),
          note: `${dim === 'modality' ? `${STAGES} ` : ''}${axis === 'any' ? 'Shows the highest tier across the clinical and commercial stages. ' : ''}Tiers come from the type, age and number of records. Open a country to read them.${shared ? ' The 30 EU and EEA countries share one approval system, so they show the same result. US approvals come from FDA. Other regulators are mostly not covered yet.' : ''}`,
        };
      });
    }));
}

// Dates of the records behind one evidence layer.
function recordDates(countries, keys) {
  const d = countries.flatMap((c) => keys.flatMap((k) => c.cells?.[k]?.dates ?? [])).sort();
  return !d.length ? 'no dated records' : d[0] === d.at(-1) ? day(d[0]) : `${day(d[0])} to ${day(d.at(-1))}, by record`;
}

// One country's trade at a time. No country is coloured by what it trades, because that would act as a ranking.
function trade(atlas) {
  if (!atlas.trade) return [];
  const key = WIDTHS.map(([, w, label]) => `<li><svg width="26" height="10" aria-hidden="true"><path d="M0 5H26" stroke="#1c1a18" stroke-width="${w}"/></svg>${label}</li>`).join('');
  return Object.entries(atlas.taxonomy.trade_groups).flatMap(([group, { label }]) => Object.keys(WAYS).map((way) => ({
    id: `trade/${group}/${way}`, theme: 'trade', item: `trade/${group}`, itemLabel: label, axis: way, axisLabel: WAYS[way],
    label: `${WAYS[way]}: ${esc(label)}`, asOf: atlas.sources.baci.data_as_of, ready: true,
    bin: () => -1, order: () => 0, text: () => '', legend: [], key,
    ask: 'Choose a country to draw its ten largest partners.',
    note: `Lines run from seller to buyer, and wider means a larger share of that country’s ${way}. Trade does not show where goods were made.`,
  })));
}

// What the globe can show. The country sidebar follows the choice.
export const GLOBE = {
  overview: 'Overview',
  regulatory: 'Regulatory standing', trials: 'Drug and biologic trials', manufacturing: 'Manufacturing evidence',
  treatment: 'Treatment evidence', trade: 'Trade', coverage: 'Evidence coverage',
};

// `overview` layers are always in the table; the chosen one joins them.
export function makeLayers(atlas) {
  const asOf = (id) => day(atlas.sources[id]?.data_as_of) || 'not loaded';
  const words = { 3: 'WHO-Listed Authority', 2: 'WHO maturity level 4', 1: 'WHO maturity level 3', 0: 'WHO transitional list only', '-1': 'On none of these WHO lists' };
  const known = (c) => c.coverage ?? [];
  const bands = atlas.taxonomy.overview?.bands;
  const unsure = (b) => { // how many countries in a band are provisional, in words beside its colour
    const held = Object.values(atlas.countries).filter((c) => c.overview?.band === b), n = held.filter((c) => c.overview.provisional).length;
    return n ? ` (${n} of ${held.length} provisional)` : '';
  };
  const dates = OVERVIEW.map((id) => atlas.sources[id]?.data_as_of).filter(Boolean).sort();
  const standing = {
    id: 'regulatory', theme: 'regulatory', label: 'Regulatory standing', ready: true, overview: true, ramp: ['#9fbc4e', '#589641', '#246a34', '#0a3d23'],
    asOf: `${asOf('who_wla')} (WHO-Listed Authorities), ${asOf('who_ml')} (maturity levels), ${asOf('who_twla')} (transitional list)`,
    bin: regulatory, order: regulatory, text: (c) => words[regulatory(c)],
    legend: [3, 2, 1, 0, -1].map((b) => [b, words[b]]),
    note: 'Shows the first match, top to bottom. The lists use separate frameworks. The transitional list holds regulators recognised under earlier WHO schemes, not yet evaluated as WHO-Listed Authorities, and runs until 31 March 2027. Absence is not a finding of weakness.',
  };
  return [
    // Older cached data has no bands, so the overview then falls back to regulatory standing.
    bands ? {
      id: 'overview', theme: 'overview', label: 'Overview, strongest to weakest', ready: true, ramp: BANDS, asOf: `${day(dates[0])} to ${day(dates.at(-1))}`,
      bin: (c) => c.overview?.band ?? -1, order: (c) => (c.overview?.band ?? -1) + 1, text: (c) => (bands[c.overview?.band] ? `${bands[c.overview.band]}${c.overview.provisional ? ', provisional' : ''}` : 'Not enough evidence'),
      legend: [...[4, 3, 2, 1, 0].map((b) => [b, `${bands[b]}${unsure(b)}`]), [-1, 'Not enough evidence']],
      note: 'A provisional band could change with a small change in the rules, or rests on extra searching. Broad bands from evidence on R&amp;D, manufacturing, regulator and health services. Not a ranking: countries in one band are not placed in order. Open a country to see why it is there.',
    } : { ...standing, id: 'overview', theme: 'overview', label: 'Overview, coloured by regulatory standing' },
    standing,
    {
      ...numeric(atlas, 'trials', 'Open drug and biologic trials', (c) => c.trials?.total || null, 'open trials',
        'Trials testing a drug, biologic, gene therapy or combination product. Countries split into three equal groups. ClinicalTrials.gov only, which leans towards the US.', 'None listed', asOf('ctgov')),
      theme: 'trials', item: 'all', itemLabel: 'All trials', group: 'All', overview: true,
    },
    ...research(atlas),
    ...evidence(atlas),
    ...trade(atlas),
    {
      id: 'coverage', theme: 'coverage', label: 'Evidence coverage', ready: true, overview: true, asOf: day(atlas.built_at.slice(0, 10)),
      bin: (c) => [-1, 0, 1, 1, 2][known(c).length], order: (c) => known(c).length,
      text: (c) => (known(c).length ? `${known(c).length} of 4 themes: ${known(c).join(', ')}` : 'No theme has enough data'),
      legend: [[2, 'All 4 themes have data'], [1, '2 or 3 themes'], [0, '1 theme'], [-1, 'No theme has enough data']],
      note: 'Shows how much this site knows, not how capable a country is. The themes are regulator, research, manufacturing and treatment.',
    },
  ];
}

export const colour = (bin, ramp = RAMP) => (bin < 0 ? NONE : ramp[bin]);
