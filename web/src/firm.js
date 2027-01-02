// One company across countries: the map of where records name it as a maker, and its page. Countries only, never sites.
import { BASIS, capacity, KIND, NOTE, products } from './companies.js';
import { drawPlaces, placesMap } from './flat.js';
import { keyOf, mapsPicture, SAVE, savable } from './picture.js';
import { asOf } from './profile.js';
import { STAGES } from './records.js';
import { esc, reportLink } from './text.js';
import { hover } from './visuals.js';

const sources = (held) => [...new Set(held.flatMap((r) => r.makes.map((m) => m.source_id)))];
const number = (held) => `${held.length} countr${held.length === 1 ? 'y' : 'ies'}`;
const place = (atlas, k) => `<button class="link" data-iso="${k}">${esc(atlas.countries[k].name)}</button>`;

// Stands in for the chosen map while a company is on show, in the same shape as the layers.
export function firmLayer(atlas, { name, held }) {
  const here = new Set(held.map((r) => atlas.countries[r.iso3]));
  return {
    theme: 'company', label: esc(name), asOf: asOf(atlas, sources(held)),
    bin: (c) => (here.has(c) ? 1 : -1), text: (c) => (here.has(c) ? `Records name ${esc(name)} as a maker here` : `No record here names ${esc(name)}`),
    legend: [[1, `Named as a maker (${number(held)})`], [-1, 'Not named in our sources']],
    places: `<p class="places">${held.map((r, i) => `<span>${place(atlas, r.iso3)}${i < held.length - 1 ? ',' : ''}</span>`).join(' ')}</p>`,
    note: `${NOTE} A country without a colour can still have a plant that our sources do not name.`,
  };
}

export function renderFirm(el, atlas, { name, held }, { shapes, onBack, onMap, onCountry }) {
  const layer = firmLayer(atlas, { name, held });
  const tax = atlas.taxonomy;
  const makes = new Set(held.flatMap((r) => r.makes.map((m) => m.item)));
  const row = (m) => `<tr><th scope="row">${esc(tax.modalities[m.item].label)}<small>${esc(tax.modality_axes[m.axis])}</small></th><td>${products(m)}</td><td>${KIND[m.evidence_class]}</td></tr>`;
  el.innerHTML = `<div><button id="back">Back</button><h2>${esc(name)}</h2>
    <p>Public records name this company as a maker in ${number(held)}, across ${makes.size} type${makes.size === 1 ? '' : 's'} of product.</p>
    <p class="muted">${NOTE} Countries are listed by name. ${STAGES}</p>
    ${placesMap(layer)}${SAVE.replace('<button', `${onMap ? '<button id="onmap">Show on the globe</button> ' : ''}<button`)}
    ${held.map((r) => `<section><h3>${place(atlas, r.iso3)}</h3><div class="scroll"><table class="made"><thead><tr><th scope="col">Type of product</th><th scope="col">Named for</th><th scope="col">Evidence</th></tr></thead><tbody>${r.makes.map(row).join('')}</tbody></table></div>${capacity(tax, r)}</section>`).join('')}
    <h3>Sources</h3><p class="cite">${sources(held).map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>, data as of ${esc(asOf(atlas, [id]))}`).join('; ')}</p>
    <p class="muted">${BASIS} Names are matched by spelling, so one group can appear under several names.</p>
    <p class="muted">Something wrong or missing? ${reportLink(name, [], 'Tell us on GitHub')}. Reports are public and need a free account.</p></div>`;
  el.querySelector('#back').onclick = onBack;
  hover(el.firstElementChild);
  drawPlaces(el, atlas, shapes, layer, onCountry);
  savable(el, atlas, name, () => ({
    title: `Countries where public records name ${name} as a maker`, key: keyOf(el.querySelector('.flatkey')), note: 'Being named does not show that a plant is running now, how much it makes, or who owns the company. A country without a colour can still have a plant that the sources do not name.',
    source: `${(sources(held)).map((id) => atlas.sources[id].name).join('; ')}, data as of ${asOf(atlas, sources(held))}.`, ...mapsPicture([el.querySelector('.flat')], 1),
  }));
  if (onMap) el.querySelector('#onmap').onclick = onMap;
  for (const b of el.querySelectorAll('[data-iso]')) b.onclick = () => onCountry(b.dataset.iso);
}
