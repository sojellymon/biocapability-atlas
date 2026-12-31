// The country card: the same headings, each with one headline and one line, for every country.
// Everything behind them is on the full profile page.
import { asOf, headlineSources } from './profile.js';
import { esc } from './text.js';

export function renderPanel(el, atlas, iso3, onClose, onProfile, onCompare) {
  const c = atlas.countries[iso3];
  const headings = atlas.taxonomy.profile_headings;
  const row = ([q, heading]) => {
    const s = c.profile[q];
    return `<div class="fact ${s.status}"><dt>${esc(heading)}</dt><dd><strong>${esc(s.headline)}</strong><span>${esc(s.note)}</span><small>Data as of ${esc(asOf(atlas, headlineSources(q, s)))}</small></dd></div>`;
  };
  el.innerHTML = `<header><h2>${esc(c.name)}</h2><button id="close">Close</button></header>
    ${c.profile && headings ? `<dl class="card">${Object.entries(headings).map(row).join('')}</dl>` : '<p>The country summary arrives with the next data build.</p>'}
    <p class="actions"><button id="full">Full profile and records</button> <button id="versus">Compare</button></p>
    <p class="muted">Every country has the same headings. This is an indicative picture from public sources, not a score. A gap means this site has no evidence yet.</p>`;
  el.hidden = false;
  el.scrollTop = 0;
  el.querySelector('#close').onclick = onClose;
  el.querySelector('#full').onclick = onProfile;
  el.querySelector('#versus').onclick = onCompare;
}
