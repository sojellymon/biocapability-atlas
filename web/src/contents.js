// "On this page": a list of a long page's headings, so a reader can jump to one. Buttons, not links, because the address holds the view.
import { esc } from './text.js';

const FEWEST = 4;
export function contents(page) {
  const heads = [...page.querySelectorAll('h3:not(:is(.glance, .plate) h3)')];
  page.querySelector('.contents')?.remove();
  if (heads.length < FEWEST) return;
  const nav = document.createElement('nav');
  nav.className = 'contents';
  nav.setAttribute('aria-label', 'On this page');
  nav.innerHTML = `<details${matchMedia('(max-width: 900px)').matches ? '' : ' open'}><summary>On this page</summary><ul>${heads.map((h) => `<li><button class="link">${esc(h.textContent)}</button></li>`).join('')}</ul></details>`;
  nav.querySelectorAll('button').forEach((b, i) => {
    b.onclick = () => {
      heads[i].tabIndex = -1;
      heads[i].focus({ preventScroll: true });
      heads[i].scrollIntoView();
    };
  });
  const first = heads[0].closest('#analysis') ?? heads[0].closest('section') ?? heads[0];
  first.before(nav);
}
