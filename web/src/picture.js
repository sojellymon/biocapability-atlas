// Saves a chart as a PNG that can stand alone: title, key, caveat, source, date and credit are drawn into it.
import { day } from './text.js';

const W = 1200, EDGE = 48, SHARP = 2, INNER = W - 2 * EDGE;
export const INK = '#1c1a18', GREY = '#545454', PAPER = '#f5ece3';
export const font = (size, weight = 400, style = '') => `${style} ${weight} ${size}px 'Inria Serif', Georgia, serif`;

// Splits text into lines that fit.
function wrap(c, text, wide) {
  const out = [];
  let line = '';
  for (const word of text.replace(/\s+/g, ' ').trim().split(' ')) {
    if (line && c.measureText(`${line} ${word}`).width > wide) { out.push(line); line = word; } else line = line ? `${line} ${word}` : word;
  }
  return line ? [...out, line] : out;
}

// The key beside a chart on the page, as colours and words.
export const keyOf = (ul) => [...(ul?.querySelectorAll('li') ?? [])].map((li) => ({ fill: getComputedStyle(li.querySelector('i')).backgroundColor, spots: li.querySelector('i').classList.contains('spotted'), label: li.textContent.trim() }));

export function swatch(c, { fill, spots }, x, y, s) {
  c.fillStyle = fill; c.fillRect(x, y, s, s);
  if (spots) { c.fillStyle = '#8a7f74'; for (const [a, b] of [[0.28, 0.28], [0.72, 0.28], [0.28, 0.72], [0.72, 0.72]]) { c.beginPath(); c.arc(x + a * s, y + b * s, 1.6, 0, 7); c.fill(); } }
  c.strokeStyle = '#8f8478'; c.lineWidth = 1; c.strokeRect(x, y, s, s);
}

// `draw(c, x, y, wide)` paints the chart itself, `high` pixels tall. A key entry can bring its own `mark(c, x, y)`.
export async function picture(atlas, { title, sub = '', key = [], note = '', source, high, draw }) {
  await Promise.all([font(20), font(20, 700)].map((f) => document.fonts.load(f)));
  const run = (c, real) => {
    let y = EDGE;
    const say = (text, f, colour, gap, after = 0) => { c.font = f; c.fillStyle = colour; for (const line of wrap(c, text, INNER)) { y += gap; if (real) c.fillText(line, EDGE, y); } y += after; };
    c.textBaseline = 'alphabetic'; c.textAlign = 'left';
    if (real) { c.fillStyle = INK; c.fillRect(EDGE, EDGE - 14, INNER, 4); }
    say(title, font(34, 700), INK, 40, 8);
    if (sub) say(sub, font(20), INK, 27, 6);
    if (key.length) {
      c.font = font(18);
      let x = EDGE;
      y += 28;
      for (const k of key) {
        const wide = 30 + c.measureText(k.label).width;
        if (x > EDGE && x + wide > W - EDGE) { x = EDGE; y += 28; }
        if (real) {
          if (k.mark) k.mark(c, x + 9, y - 6);
          else swatch(c, k, x, y - 15, 18);
          c.fillStyle = INK; c.font = font(18); c.fillText(k.label, x + 27, y);
        }
        x += wide + 24;
      }
      y += 10;
    }
    y += 14;
    if (real) { c.save(); draw(c, EDGE, y, INNER); c.restore(); c.textAlign = 'left'; c.textBaseline = 'alphabetic'; }
    y += high + 10;
    if (note) say(note, font(16), GREY, 22, 4);
    say(source, font(16), GREY, 22, 4);
    say(`BioCapability Atlas, ${(location.host + location.pathname).replace(/\/$/, '')}. Data built ${day(atlas.built_at.slice(0, 10))}. CC BY-NC 4.0.`, font(16, 700), INK, 24);
    return y + EDGE - 16;
  };
  const canvas = document.createElement('canvas'), tall = run(canvas.getContext('2d'), false); // once to measure, once to paint
  canvas.width = W * SHARP; canvas.height = Math.ceil(tall) * SHARP;
  const c = canvas.getContext('2d');
  c.scale(SHARP, SHARP);
  c.fillStyle = PAPER; c.fillRect(0, 0, W, tall + 1);
  run(c, true);
  return canvas;
}

export const SAVE = '<p class="actions"><button data-picture>Save as a picture</button> <span role="status" class="muted"></span></p>';
// `what()` gives the picture's parts when the button is pressed, so it shows what is on the page at that moment.
export function savable(el, atlas, name, what) {
  const button = el.querySelector('[data-picture]'), said = button.parentElement.querySelector('[role=status]');
  button.onclick = async () => {
    try {
      const canvas = await picture(atlas, what()), blob = await new Promise((done) => canvas.toBlob(done, 'image/png')), url = URL.createObjectURL(blob);
      const a = Object.assign(document.createElement('a'), { href: url, download: `biocapability-atlas-${name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}-${atlas.built_at.slice(0, 10)}.png` });
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      said.textContent = 'Saved.';
    } catch { said.textContent = 'The picture could not be made in this browser.'; }
  };
}

// Flat maps in a row or a grid, each with its name above and a line below. `canvases` are the maps on the page, drawn again at full sharpness.
export function mapsPicture(canvases, across, names = [], below = []) {
  const gap = 28, wide = (INNER - gap * (across - 1)) / across, map = wide * 0.494, size = across > 2 ? 16 : 20, top = names.length ? size * 2.4 : 0, foot = below.length ? 30 : 0, row = top + map + foot + 14;
  return { high: Math.ceil(canvases.length / across) * row, draw(c, x0, y0) {
    canvases.forEach((m, i) => {
      const x = x0 + (i % across) * (wide + gap), y = y0 + Math.floor(i / across) * row;
      c.fillStyle = INK;
      if (names[i]) { c.font = font(size, 700); const lines = wrap(c, names[i], wide); lines.forEach((l, j) => c.fillText(l, x, y + top - 8 - (lines.length - 1 - j) * (size + 2))); }
      c.drawImage(m.again(wide, SHARP), x, y + top, wide, map);
      if (below[i]) { c.font = font(15); c.fillText(below[i], x, y + top + map + 18); }
    });
  } };
}
