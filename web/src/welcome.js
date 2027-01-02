// The opening view: what the site is, how to start, and a few findings picked by the pipeline's fixed rules.
import { asOf } from './profile.js';
import { day, esc } from './text.js';

export function renderWelcome(el, atlas, { onClose, onFind, onTurn }) {
  const basis = (h) => [
    ...h.sources.map((id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>, data as of ${esc(asOf(atlas, [id]))}`),
    ...(h.atlas ? [`Atlas records, data as of ${esc(day(atlas.built_at.slice(0, 10)))}`] : []),
  ].join('; ');
  const date = (h) => (h.sources.length ? asOf(atlas, h.sources) : day(atlas.built_at.slice(0, 10)));
  const found = atlas.highlights ?? [];
  el.innerHTML = `<header><h2>What can each country <em>research, make and treat?</em></h2><button id="dismiss">Close</button></header>
    <p>This atlas gathers public evidence of pharma and biotech capability, country by country. The map groups countries into broad bands by the evidence held. It gives no scores or positions.</p>
    <p class="start"><button id="start">Find a country</button> <span>or select one on the globe.</span></p>
    ${found.length ? `<h3>What the data shows</h3>${found.map((h, i) => `<div class="finding"><h4>${esc(h.theme)}</h4><p>${esc(h.text)} </p><p class="does">${h.turn ? `<button class="link" data-turn="${i}" aria-pressed="false">Show on the globe</button>` : ''}<a href="#${esc(h.link)}">${esc(h.see)}</a></p>
      <details><summary>Data as of ${esc(date(h))}. Basis and source</summary><p>${esc(h.basis)}</p><p>${basis(h)}.</p></details></div>`).join('')}` : ''}`;
  el.querySelector('#dismiss').onclick = onClose;
  el.querySelector('#start').onclick = onFind;
  const turns = el.querySelectorAll('[data-turn]');
  for (const b of turns) b.onclick = () => { if (!onTurn(found[b.dataset.turn].turn)) return; for (const x of turns) x.setAttribute('aria-pressed', String(x === b)); };
}
