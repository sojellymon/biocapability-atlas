// Each layer maps a country to a colour, a legend and a plain-words value.
// Ramp steps are validated for the dark surface; the lightest means most.
const RAMP = ['#1757ac', '#338ced', '#9dc8f7'];
const NONE = '#33454f';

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

function numeric(atlas, id, label, get, unit, note, empty) {
  const t = byThirds(atlas, get);
  const f = (n) => n.toLocaleString('en-GB');
  return {
    id, label, ready: !!t,
    bin: (c) => (t ? t.bin(get(c)) : -1),
    text: (c) => (get(c) == null ? empty : `${f(get(c))} ${unit}`),
    legend: t && [[2, `${f(t.cuts[1])} to ${f(t.max)}`], [1, `${f(t.cuts[0])} to ${f(t.cuts[1] - 1)}`], [0, `Under ${f(t.cuts[0])}`], [-1, empty]],
    note,
  };
}

export function makeLayers(atlas) {
  const words = { 2: 'WHO-Listed Authority', 1: 'WHO maturity level 4', 0: 'WHO maturity level 3', '-1': 'On neither WHO list' };
  return [
    {
      id: 'regulatory', label: 'Regulatory standing', ready: true,
      bin: regulatory, text: (c) => words[regulatory(c)],
      legend: [2, 1, 0, -1].map((b) => [b, words[b]]),
      note: 'Shows the first match, top to bottom. The two lists use separate frameworks, and absence from both is not a finding of weakness.',
    },
    numeric(atlas, 'trials', 'Open clinical trials', (c) => c.trials?.total ?? null, 'open trials',
      'Countries split into three equal groups. ClinicalTrials.gov only, which leans towards the US.', 'None listed'),
    numeric(atlas, 'uhc', 'Health service coverage', (c) => c.uhc?.value ?? null, 'out of 100',
      'WHO index of essential services. Context, not biotech capability.', 'No figure'),
  ];
}

export const colour = (bin) => (bin < 0 ? NONE : RAMP[bin]);
