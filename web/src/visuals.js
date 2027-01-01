// Small helpers shared by the charts.
import { esc } from './text.js';

export const dark = '#0a3d23', mid = '#377a39', light = '#8bb54e', quiet = '#cbbba8', red = '#b00518';
export const num = (x) => x.toLocaleString('en-GB');
export const list = (a) => new Intl.ListFormat('en-GB').format(a);
// "the United States", for use inside a sentence.
export const the = (name) => (/^(United|Netherlands|Philippines|Bahamas|Gambia|Maldives|Solomon|Marshall)/.test(name) ? `the ${name}` : name);
export const upper = (s) => s[0].toUpperCase() + s.slice(1);
export const link = (atlas, id) => `<a href="${esc(atlas.sources[id].url)}" target="_blank" rel="noopener">${esc(atlas.sources[id].name)}</a>`;

// What the pointer, or a tap, reads out over any mark with a data-t. Every chart also says the same in text or a table.
export function hover(el) {
  el.querySelector('.readout')?.remove();
  const box = Object.assign(document.createElement('div'), { className: 'readout', hidden: true });
  el.append(box);
  const say = (e) => {
    const mark = e.target.closest?.('[data-t]');
    box.hidden = !mark;
    if (!mark) return;
    box.textContent = mark.dataset.t;
    box.style.left = `${Math.max(8, Math.min(e.clientX + 14, innerWidth - box.offsetWidth - 8))}px`;
    box.style.top = `${Math.max(8, Math.min(e.clientY + 16, innerHeight - box.offsetHeight - 8))}px`;
  };
  el.onpointermove = el.onpointerdown = say;
  el.onpointerleave = () => { box.hidden = true; };
}
