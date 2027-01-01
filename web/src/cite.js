// A ready-made citation for the page on show, with its date and address.
import { day, esc } from './text.js';

const today = () => day(new Date().toISOString().slice(0, 10));
export const citation = (atlas, title) => `BioCapability Atlas. “${title}”. Data built ${day(atlas.built_at.slice(0, 10))}. ${location.href} (accessed ${today()}). Licence: CC BY-NC 4.0.`;

// Folded at the foot of a page. The text is made when it opens, because the address may still be changing before that.
export function addCite(el, atlas, title) {
  el.querySelector('.citing')?.remove();
  const box = Object.assign(document.createElement('details'), { className: 'citing' });
  box.innerHTML = '<summary>Cite this page</summary><p class="quote"></p><p class="actions"><button>Copy</button> <span role="status" class="muted"></span></p><p class="muted">For a single figure or record, cite its own source as well. Each is named beside it.</p>';
  const quote = box.querySelector('.quote'), said = box.querySelector('[role=status]');
  box.ontoggle = () => { if (box.open) quote.textContent = citation(atlas, title); };
  box.querySelector('button').onclick = async () => {
    try { await navigator.clipboard.writeText(quote.textContent); said.textContent = 'Copied.'; } catch { getSelection().selectAllChildren(quote); said.textContent = 'Press Ctrl+C, or ⌘C, to copy the selected text.'; }
  };
  (el.firstElementChild ?? el).append(box);
}
