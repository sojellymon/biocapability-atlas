import { esc } from './text.js';

// Finds countries, products, medicines, diseases and companies from what people actually type: common names, ISO codes, no accents, part of a name, or a small slip.
const ALIASES = {
  GBR: 'uk|great britain|britain|england|scotland|wales|northern ireland', USA: 'us|usa|america|united states of america', ARE: 'uae|emirates', SAU: 'ksa',
  TUR: 'turkey', CZE: 'czech republic', CIV: 'ivory coast', KOR: 'republic of korea', PRK: 'dprk', NLD: 'holland',
  MMR: 'burma', SWZ: 'swaziland', MKD: 'macedonia', CPV: 'cabo verde', COD: 'drc|democratic republic of the congo|congo kinshasa',
  COG: 'congo brazzaville', TLS: 'east timor', PSE: 'state of palestine', RUS: 'russian federation', VAT: 'holy see',
};
const plain = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
// The file that holds a company or medicine, by first letter. `shelf` in pipelines/build.py must agree.
export const shelf = (name) => (/^[a-z]/.test(plain(name)) ? plain(name)[0].toUpperCase() : '0');
const SHOWN = 6; // the most listed in one group

// How many letters must change, counting two swapped neighbours as one. Gives up above `most`.
function slips(a, b, most) {
  if (Math.abs(a.length - b.length) > most) return most + 1;
  let before = [], last = [...Array(b.length + 1).keys()];
  for (let i = 1; i <= a.length; i++) {
    const now = [i];
    for (let j = 1; j <= b.length; j++) {
      now[j] = Math.min(last[j] + 1, now[j - 1] + 1, last[j - 1] + (a[i - 1] !== b[j - 1]));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) now[j] = Math.min(now[j], before[j - 2] + 1);
    }
    before = last; last = now;
  }
  return last[b.length];
}

// 0 for a whole name, 1 for its start, 2 for the start of a later word, 3 for no match. Only the main name, listed first, can match
// on a later word, or “Ireland” would offer the United Kingdom through Northern Ireland.
const fit = (q, names) => Math.min(...names.map((n, i) => (n === q ? 0 : n.startsWith(q) ? 1 : i === 0 && ` ${n}`.includes(` ${q}`) ? 2 : 3)));
const order = (a, b) => a.fit - b.fit || a.label.localeCompare(b.label);
function rank(q, entries) {
  // One or two letters match only a code or the start of a country's own name, or they would list half the site.
  const ok = (e) => (q.length < 3 ? e.fit === 0 || (e.kind === 'country' && e.names[0].startsWith(q)) : e.fit < 3);
  return entries.map((e) => ({ ...e, fit: fit(q, e.names) })).filter(ok).sort(order);
}
// Names a letter or two out, when nothing matches. Also compares with the first word of each name.
function near(q, entries) {
  if (q.length < 4) return [];
  const most = q.length < 7 ? 1 : 2;
  const all = entries.map((e) => ({ ...e, fit: 3, off: Math.min(...e.names.flatMap((n) => [n, n.split(' ')[0]]).map((n) => slips(q, n, most))) })).filter((e) => e.off <= most);
  const least = Math.min(...all.map((e) => e.off));
  return all.filter((e) => e.off === least).sort(order);
}

// Modalities and disease areas by the names people type, including some well-known brands. Anything else goes through the pipeline's own tag rules (index/topics.json).
const TOPICS = {
  'modality/sm_api': 'api|apis|active ingredient|active pharmaceutical ingredient|small molecule|small molecules', 'modality/sm_dp': 'tablets|tablet|capsules|generics|oral solids',
  'modality/peptide': 'glp 1|ozempic|wegovy|mounjaro|zepbound', 'modality/oligo': 'oligos|oligo|aso|rnai|spinraza|leqvio',
  'modality/mab_mamm': 'mabs|mab|antibodies|antibody|biologics|biosimilars|biosimilar|recombinant proteins|cho|humira|keytruda|herceptin|opdivo|stelara|dupixent', 'modality/protein_micro': 'insulin|microbial|e coli|growth hormone',
  'modality/adc': 'adc|adcs|enhertu|kadcyla', 'modality/vaccine': 'vaccines|vaccine', 'modality/mrna': 'mrna|lnp|comirnaty|spikevax', 'modality/vector': 'viral vectors|vectors|aav|lentivirus|zolgensma|luxturna',
  'modality/cell_auto': 'car t|cell therapy|cell therapies|kymriah|yescarta|carvykti', 'modality/cell_allo': 'allogeneic', 'modality/gene': 'gene therapy|crispr|gene editing',
  'modality/radio': 'radiopharma|radioligands|pet tracers|pluvicto|lutathera', 'modality/plasma': 'plasma|blood products|albumin', 'modality/fillfinish': 'fill finish|sterile|aseptic|injectables',
  'treatment/haem_onc': 'blood cancer|leukaemia|lymphoma', 'treatment/solid_onc': 'cancer|oncology|tumours|tumors', 'treatment/infect': 'infection|infections|infectious diseases',
  'treatment/cardio': 'heart disease', 'treatment/metabolic': 'diabetes|obesity|endocrine', 'treatment/neuro': 'neuroscience|cns', 'treatment/mental': 'psychiatry',
  'treatment/immuno': 'immunology|inflammation|autoimmune', 'treatment/rare': 'rare disease|rare diseases', 'treatment/ophth': 'eye disease', 'treatment/renal': 'kidney disease',
  'treatment/maternal': 'pregnancy', 'treatment/gastro': 'liver disease',
};

// Regions by the names people use. World Bank regions, so some names fit two.
const REGIONS = {
  'Europe and Central Asia': 'europe|european union|eea|central asia|asia', 'Sub-Saharan Africa': 'africa', 'Latin America and Caribbean': 'latam|south america|central america|caribbean',
  'East Asia and Pacific': 'apac|asia|asia pacific|oceania|pacific|south east asia|southeast asia', 'Middle East, North Africa, Afghanistan and Pakistan': 'mena|middle east|north africa|africa|gulf|gcc', 'South Asia': 'asia',
};
// What people look for that the atlas leaves out, said plainly instead of offering a near name.
const NOT_HERE = [
  ['cdmo|cdmos|cmo|cmos|contract manufacturer|contract manufacturers|contract manufacturing|outsourcing', 'The atlas does not mark which companies are contract manufacturers. Modalities shows who is named as a maker of each.'],
  ['price|prices|pricing|cost|costs|reimbursement', 'The atlas does not cover prices or reimbursement.'],
  ['sales|revenue|market|market size|market share', 'The atlas does not cover sales or market size.'],
  ['city|cities|site|sites|plant|plants|factory|factories|address', 'The atlas works at country level, so it does not show cities or sites.'],
  ['device|devices|medical devices|diagnostics|medtech', 'The atlas covers medicines, not devices or diagnostics.'],
  ['capacity|volume|litres', 'Capacity shows only where a company has published the figure itself. Look under Manufacturing in a country’s profile.'],
].flatMap(([names, text]) => names.split('|').map((n) => [n, text]));
const notHere = new Map(NOT_HERE);

// Everything that can be searched. `suggest` gives what matches, in groups. `slow` loads the product rules, and the company and medicine names.
export function makeSearch({ countries, taxonomy: tax }, { rules, companies, medicines }) {
  const places = Object.entries(countries).map(([id, c]) => ({ kind: 'country', id, label: c.name, names: [c.name, id, ...(ALIASES[id]?.split('|') ?? [])].map(plain) }));
  const topics = [['modality', tax.modalities, 'product'], ['treatment', tax.areas, 'disease']].flatMap(([dim, items, kind]) => Object.entries(items)
    .map(([k, v]) => ({ kind, id: `${dim}/${k}`, label: v.label, names: [v.label, ...(TOPICS[`${dim}/${k}`]?.split('|') ?? [])].map(plain) })));
  const regions = [...new Set(Object.values(countries).map((c) => c.region).filter(Boolean))].map((r) => ({ kind: 'region', id: r, label: r, where: Object.values(countries).filter((c) => c.region === r).length, names: [r, ...(REGIONS[r]?.split('|') ?? [])].map(plain) }));
  let tests = {}, firms = [], drugs = [], started = null;
  const slow = () => (started ??= Promise.all([rules(), companies(), medicines()]).then(([r, c, m]) => {
    tests = r;
    firms = Object.entries(c).map(([name, where]) => ({ kind: 'company', id: name, label: name, where, names: [plain(name)] }));
    drugs = Object.entries(m).map(([name, [where, ...also]]) => ({ kind: 'medicine', id: name, label: name, where, names: [name, ...also].map(plain) }));
  }).catch((e) => { started = null; throw e; }));

  function suggest(typed, kinds = Object.keys(GROUPS)) {
    const q = plain(typed);
    if (!q) return [];
    const all = [...places, ...regions, ...topics, ...drugs, ...firms].filter((e) => kinds.includes(e.kind));
    let hits = rank(q, all);
    // The pipeline's own tag rules know many medicines and conditions by name.
    if (q.length > 3) hits.push(...topics.filter((t) => kinds.includes(t.kind) && tests[t.id] && !hits.some((h) => h.id === t.id) && new RegExp(tests[t.id], 'i').test(typed)).map((t) => ({ ...t, fit: 1 })));
    const guess = !hits.length;
    if (guess) hits = near(q, all);
    // Says why a result is there when its own name does not.
    const why = (e) => {
      if (e.kind === 'region') return `${e.where} countries and territories`;
      if (e.kind === 'company') return `named in ${e.where.length === 1 ? countries[e.where[0]].name : `${e.where.length} countries`}`;
      if (e.kind === 'medicine' && (guess || fit(q, e.names.slice(0, 1)) < 3)) return `makers in ${e.where} countr${e.where === 1 ? 'y' : 'ies'} on record`;
      return guess || fit(q, e.names.slice(0, e.kind === 'country' ? 2 : 1)) < 3 ? '' : `for “${typed.trim()}”`;
    };
    return kinds.map((kind) => {
      const mine = hits.filter((h) => h.kind === kind);
      return { kind, guess, items: mine.slice(0, SHOWN).map((e) => ({ ...e, why: why(e) })), more: Math.max(0, mine.length - SHOWN) };
    }).filter((g) => g.items.length);
  }
  return { suggest, slow, note: (typed) => notHere.get(plain(typed)) ?? '' };
}

const GROUPS = { country: 'Countries', region: 'Regions', medicine: 'Medicines', product: 'Products', disease: 'Diseases', company: 'Companies' };
// A text box with a grouped list under it. Arrow keys move, Enter takes the marked or only result, Escape shuts the list.
export function attach(input, { search, kinds, onPick, onMiss }) {
  const id = `${input.id}-hits`, box = Object.assign(document.createElement('div'), { id, className: 'hits', hidden: true });
  box.setAttribute('role', 'listbox');
  box.setAttribute('aria-label', 'Suggestions');
  input.after(box);
  for (const [k, v] of Object.entries({ role: 'combobox', autocomplete: 'off', 'aria-autocomplete': 'list', 'aria-controls': id, 'aria-expanded': 'false' })) input.setAttribute(k, v);
  let flat = [], at = -1;
  const shut = () => { box.hidden = true; at = -1; input.setAttribute('aria-expanded', 'false'); input.removeAttribute('aria-activedescendant'); };
  const mark = (i) => {
    at = i;
    box.querySelectorAll('[role=option]').forEach((o, j) => o.setAttribute('aria-selected', String(j === i)));
    const o = box.querySelector('[aria-selected=true]');
    if (!o) return input.removeAttribute('aria-activedescendant');
    input.setAttribute('aria-activedescendant', o.id);
    o.scrollIntoView({ block: 'nearest' });
  };
  function show() {
    const note = kinds ? '' : search.note(input.value);
    const groups = search.suggest(input.value, kinds).filter((g) => !(note && g.guess)); // a plain answer beats a near name
    flat = groups.flatMap((g) => g.items);
    let i = 0;
    const option = (e) => `<div role="option" id="${id}-${i}" data-i="${i++}" aria-selected="false">${esc(e.label)}${e.why ? ` <span>${esc(e.why)}</span>` : ''}</div>`;
    box.innerHTML = `${note ? `<p class="nothere">${esc(note)}</p>` : ''}${groups[0]?.guess ? '<p>Did you mean:</p>' : ''}${groups.map((g) => `<div role="group" aria-label="${GROUPS[g.kind]}"><h3 aria-hidden="true">${GROUPS[g.kind]}</h3>${g.items.map(option).join('')}${g.more ? `<p>${g.more} more. Type more of the name.</p>` : ''}</div>`).join('')}`;
    box.hidden = !flat.length && !note;
    input.setAttribute('aria-expanded', String(!box.hidden));
    mark(-1);
  }
  const take = (e) => { shut(); input.value = e.label; onPick(e); };
  // Enter with nothing marked takes a whole name or the only result. Otherwise the reader chooses.
  async function enter() {
    const typed = input.value;
    if (!typed.trim()) return;
    try { await search.slow(); } catch { /* countries and main topics still work */ }
    if (input.value !== typed) return;
    show();
    const whole = flat.filter((e) => e.fit === 0);
    const drug = whole.filter((e) => e.kind === 'medicine'); // “Humira” is a medicine first, and an antibody second
    if (whole.length === 1 || drug.length === 1) take(drug[0] ?? whole[0]);
    else if (flat.length === 1 && flat[0].fit < 3) take(flat[0]);
    else if (flat.length) mark(0);
    else onMiss(typed.trim());
  }
  const fresh = () => search.slow().then(() => document.activeElement === input && !box.hidden && at < 0 && show(), () => {});
  input.addEventListener('focus', fresh);
  input.addEventListener('input', () => {
    show();
    search.slow().then(() => document.activeElement === input && input.value && at < 0 && show(), () => {});
  });
  input.addEventListener('blur', shut);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') { e.preventDefault(); if (at >= 0) take(flat[at]); else enter(); }
    if (e.key === 'Escape' && !box.hidden) { e.stopPropagation(); shut(); }
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (box.hidden) show();
      if (flat.length) mark((at + (e.key === 'ArrowDown' ? 1 : at < 0 ? 0 : -1) + flat.length) % flat.length);
    }
  });
  box.addEventListener('mousedown', (e) => e.preventDefault()); // the box keeps the keyboard, so the list stays open for the click
  box.addEventListener('click', (e) => { const o = e.target.closest('[role=option]'); if (o) take(flat[o.dataset.i]); });
  return { enter };
}
