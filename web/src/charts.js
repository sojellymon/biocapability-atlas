// The charts page: what rests on one country for the EU's biologics, and ten years of trials across countries.
import { counts } from './modality.js';
import { font, GREY, INK, SAVE, savable } from './picture.js';
import { asOf } from './profile.js';
import { esc } from './text.js';
import { dark, hover, link, list, mid, num, quiet, red, the, upper } from './visuals.js';

const sum = (a) => a.reduce((x, y) => x + y, 0);
const choices = (atlas, keys, now) => keys.map((k) => `<option value="${esc(k)}" ${k === now ? 'selected' : ''}>${esc(atlas.countries[k].name)}</option>`).join('');
const byName = (atlas, keys) => [...keys].sort((a, b) => atlas.countries[a].name.localeCompare(atlas.countries[b].name));

// Each modality's two counts on one line: countries that test it and countries with a record of making it.
function gaps(el, atlas, onModality) {
  const { modalities, profile_rules: rules } = atlas.taxonomy, least = rules?.standout_trials ?? 10;
  const rows = Object.entries(modalities).filter(([, x]) => x.tracked).map(([m, { label }]) => ({ m, label, ...counts(atlas, m) }));
  const top = Math.max(1, ...rows.flatMap((r) => [r.tested, r.made])), at = (v) => (3 + (88 * v) / top).toFixed(2);
  const told = (atlas.highlights ?? []).find((h) => h.theme === 'Testing and making')?.text;
  const made = [...new Set(Object.values(atlas.countries).flatMap((c) => Object.entries(c.cells ?? {}).filter(([k]) => k.startsWith('modality/')).flatMap(([, x]) => x.sources ?? [])))];
  const line = ({ m, label, tested, made: on }) => { const lo = Math.min(tested, on), hi = Math.max(tested, on); return `<li><button class="link" data-modality="${esc(m)}">${esc(label)}</button>
    <span class="rail" data-t="${esc(`${label}. Tested in ${tested}, made in ${on}, on record.`)}"><s style="left:${at(lo)}%;right:${100 - at(hi)}%"></s><i style="left:${at(tested)}%"></i><i class="on" style="left:${at(on)}%"></i><b style="right:${100 - at(lo)}%">${lo === hi ? '' : lo}</b><b style="left:${at(hi)}%">${hi}</b></span></li>`; };
  el.innerHTML = `${told ? `<p class="say">${esc(told)}</p>` : ''}
    <ul class="marks gapkey"><li><i></i>Tested: countries with at least ${least} open trials</li><li><i class="on"></i>Made: countries with any record of making</li></ul>
    <ul class="gaps">${rows.map(line).join('')}</ul>
    <p class="muted">Modalities are in the atlas’s usual order. The two counts have different thresholds, and one record is enough to count as made, including for trials. Trials never count as evidence of making. A missing record can be a gap in this site. The other ${Object.keys(modalities).length - rows.length} modalities are left out because their trials are not tagged.</p>
    <details><summary>The figures</summary><div class="scroll"><table><thead><tr><th scope="col">Modality</th><th scope="col" class="n">Countries testing</th><th scope="col" class="n">Countries making, on record</th><th scope="col" class="n">With an official record</th></tr></thead><tbody>${rows.map((r) => `<tr><th scope="row">${esc(r.label)}</th><td class="n">${r.tested}</td><td class="n">${r.made}</td><td class="n">${r.official}</td></tr>`).join('')}</tbody></table></div></details>
    <p class="cite">Trials: ${link(atlas, 'ctgov')}, data as of ${esc(asOf(atlas, ['ctgov']))}. Manufacturing records: data as of ${esc(asOf(atlas, made))}.</p>${SAVE}`;
  const ring = (c, x, y, on) => { c.beginPath(); c.arc(x, y, 8, 0, 7); c.fillStyle = on ? dark : '#f5ece3'; c.fill(); c.lineWidth = 3.5; c.strokeStyle = on ? dark : '#b8651b'; c.stroke(); };
  savable(el, atlas, 'tested-and-made', () => ({
    title: told ?? 'Countries testing and making each modality', note: 'The two counts have different thresholds, and one record is enough to count as made, including for trials. Trials never count as evidence of making. A missing record can be a gap in the atlas.',
    source: el.querySelector('.cite').textContent, high: rows.length * 40,
    key: [[`Tested: countries with at least ${least} open trials`, false], ['Made: countries with any record of making', true]].map(([label, on]) => ({ label, mark: (c, x, y) => ring(c, x, y, on) })),
    draw: (c, x0, y0, w) => rows.forEach((r, i) => {
      const y = y0 + i * 40 + 20, left = x0 + 330, x = (v) => left + (Number(at(v)) / 100) * (w - 330), lo = Math.min(r.tested, r.made), hi = Math.max(r.tested, r.made);
      c.fillStyle = INK; c.font = font(18); c.textAlign = 'left'; c.fillText(r.label, x0, y + 6);
      c.fillStyle = quiet; c.fillRect(x(lo), y - 1.5, x(hi) - x(lo), 3);
      c.fillStyle = '#d6cabd'; c.fillRect(x0, y + 19, w, 1);
      ring(c, x(r.tested), y, false); ring(c, x(r.made), y, true);
      c.fillStyle = INK; c.font = font(18, 700); c.fillText(hi, x(hi) + 17, y + 6);
      if (lo !== hi) { c.textAlign = 'right'; c.fillText(lo, x(lo) - 17, y + 6); }
    }),
  }));
  for (const b of el.querySelectorAll('[data-modality]')) b.onclick = () => onModality(b.dataset.modality);
}

// One square for each EU-authorised biologic. The documents name every authorised maker, so a product with none left has none at all.
function without(el, atlas, products, chosen, onOff) {
  const names = (ks) => list(byName(atlas, ks).map((k) => the(atlas.countries[k].name)));
  const makers = byName(atlas, new Set(products.flatMap(([, , ks]) => ks)));
  const off = makers.includes(chosen) ? chosen : makers.includes('USA') ? 'USA' : makers[0];
  const label = (m) => atlas.taxonomy.modalities[m].label;
  const all = products.filter(([, , ks]) => ks.length === 1 && ks[0] === off), some = products.filter(([, , ks]) => ks.length > 1 && ks.includes(off));
  const rows = (ps) => `<div class="scroll"><table><thead><tr><th scope="col">Product</th><th scope="col">Modality</th><th scope="col">Countries with a named maker</th></tr></thead><tbody>${ps.map(([p, m, ks]) => `<tr><th scope="row">${esc(p)}</th><td>${esc(label(m))}</td><td>${esc(upper(names(ks)))}</td></tr>`).join('')}</tbody></table></div>`;
  const fold = (title, ps) => (ps.length ? `<details><summary>${title} (${ps.length})</summary>${rows(ps)}</details>` : '');
  const where = the(atlas.countries[off].name);
  el.innerHTML = `<p><label>Switch off <select id="off">${choices(atlas, makers, off)}</select></label></p>
    <p class="say" role="status">Without ${esc(where)}, <b>${all.length}</b> of ${products.length} EU-authorised biologics would have no named maker of the active substance. Another <b>${some.length}</b> would lose some of theirs.</p>
    <div class="squares" role="img" aria-label="One square for each of ${products.length} products. The lists below name them.">${products.map(([p, m, ks]) => `<i class="${ks.includes(off) ? (ks.length === 1 ? 'gone' : 'part') : ''}" data-t="${esc(`${p}. ${label(m)}. Named makers in ${names(ks)}.`)}"></i>`).join('')}</div>
    <ul class="marks"><li><i class="gone"></i>Every named maker is there</li><li><i class="part"></i>Some there, some elsewhere</li><li><i></i>No named maker there</li></ul>
    ${fold('Products with every named maker there', all)}${fold('Products with some makers there', some)}
    <p class="muted">Each square is one product, grouped by modality. EMA documents name every maker authorised for the EU product, so this covers active substances of EU biologics only. Products for other markets can have other makers. It shows who is authorised, not stock, volume or how likely a stoppage is.</p>
    <p class="cite">${['ema_sites', 'ema_medicines'].map((id) => link(atlas, id)).join('; ')}, data as of ${esc(asOf(atlas, ['ema_sites', 'ema_medicines']))}</p>${SAVE}`;
  const tile = (c, x, y, s, how) => { c.fillStyle = how === 'gone' ? red : quiet; c.fillRect(x, y, s, s); if (how === 'part') { c.fillStyle = red; c.beginPath(); c.moveTo(x, y); c.lineTo(x + s, y); c.lineTo(x, y + s); c.fill(); } };
  const ACROSS = 42, side = 1104 / ACROSS;
  savable(el, atlas, `without-${atlas.countries[off].name}`, () => ({
    title: el.querySelector('.say').textContent, source: el.querySelector('.cite').textContent, high: Math.ceil(products.length / ACROSS) * side,
    note: 'Each square is one product, grouped by modality. EMA documents name every maker authorised for the EU product. Products for other markets can have other makers. This shows who is authorised, not stock, volume or how likely a stoppage is.',
    key: [['Every named maker is there', 'gone'], ['Some there, some elsewhere', 'part'], ['No named maker there', '']].map(([label, how]) => ({ label, mark: (c, x, y) => tile(c, x - 9, y - 9, 18, how) })),
    draw: (c, x0, y0) => products.forEach(([, , ks], i) => tile(c, x0 + (i % ACROSS) * side, y0 + Math.floor(i / ACROSS) * side, side - 4, ks.includes(off) ? (ks.length === 1 ? 'gone' : 'part') : '')),
  }));
  el.querySelector('#off').onchange = (e) => { without(el, atlas, products, e.target.value, onOff); onOff(e.target.value); el.querySelector('#off').focus(); };
}

// Trials started each year. The two countries with the most in the latest year are always drawn; the reader picks a third.
function decade(el, atlas, chosen, onLine) {
  const years = atlas.trend_years ?? [], C = atlas.countries, y = (k) => C[k].trends.started, name = (k) => C[k].name;
  const with_ = byName(atlas, Object.keys(C).filter((k) => C[k].trends && sum(y(k)) >= atlas.taxonomy.coverage_min_trials));
  if (years.length < 2 || with_.length < 3) { el.innerHTML = '<p>The yearly figures arrive with the next data build.</p>'; return; }
  const least = atlas.taxonomy.profile_rules.highlight_starts, big = with_.filter((k) => sum(y(k).slice(0, 3)) >= least);
  const [a, b] = [...with_].sort((p, q) => y(q).at(-1) - y(p).at(-1));
  const rest = with_.filter((k) => k !== a && k !== b), me = rest.includes(chosen) ? chosen : rest.includes('GBR') ? 'GBR' : rest[0];
  const last = y(a).findLastIndex((v, i) => v <= y(b)[i]); // the latest year the other one had as many
  const told = `In ${years.at(-1)}, ${num(y(a).at(-1))} trials started with a site in ${the(name(a))} and ${num(y(b).at(-1))} in ${the(name(b))}. ${last >= 0 ? `${upper(the(name(b)))} had as many or more until ${years[last]}.` : `In ${years[0]} it was ${num(y(a)[0])} and ${num(y(b)[0])}.`}`;
  const spark = (k) => { const v = y(k), top = Math.max(...v); return `<button data-line="${k}" ${k === me ? 'aria-pressed="true"' : ''} data-t="${esc(`${name(k)}. ${v.map((n, i) => `${years[i]}: ${num(n)}`).join(', ')}`)}"><svg viewBox="0 0 ${years.length * 12} 46" preserveAspectRatio="none" aria-hidden="true">${v.map((n, i) => `<rect x="${i * 12}" y="${46 - (44 * n) / top}" width="9.6" height="${(44 * n) / top}" fill="${i >= years.length - 3 ? dark : '#a9bd88'}"/>`).join('')}</svg><b>${esc(name(k))}</b><span>${num(v[0])} to ${num(v.at(-1))}</span></button>`; };
  el.innerHTML = `<p class="say">${esc(told)}</p>
    <p><label>Also show <select id="line">${choices(atlas, rest, me)}</select></label></p>
    <svg class="lines" role="img" aria-label="Trials started each year, ${years[0]} to ${years.at(-1)}. The table below gives the figures."></svg>
    <p class="muted">Drug and biologic trials with a site in each country, by the year they started. A trial in several countries counts in each. Grey lines are the other countries with at least ${least} starts from ${years[0]} to ${years[2]}. Late registration can still raise the latest years. ClinicalTrials.gov leans towards the US and misses trials listed only on other registers, such as China’s.</p>
    <h4>Country by country</h4><p class="muted">Each on its own scale, A to Z, so compare shapes, not heights. The last three years are darker. Select one to draw it above.</p>
    <div class="sparks">${big.map(spark).join('')}</div>
    <details><summary>The figures</summary><div class="scroll"><table><thead><tr><th scope="col">Country</th>${years.map((v) => `<th scope="col" class="n">${v}</th>`).join('')}</tr></thead><tbody>${byName(atlas, new Set([...big, a, b, me])).map((k) => `<tr><th scope="row">${esc(name(k))}</th>${y(k).map((v) => `<td class="n">${num(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>
    <p class="cite">${link(atlas, 'ctgov')}, data as of ${esc(asOf(atlas, ['ctgov']))}. <a href="#layer=starts/${years.at(-1)}">See each year on the globe</a></p>${SAVE}`;
  const pick = (k, focus) => { decade(el, atlas, k, onLine); onLine(k); el.querySelector(focus)?.focus({ preventScroll: true }); };
  el.querySelector('#line').onchange = (e) => pick(e.target.value, '#line');
  for (const s of el.querySelectorAll('[data-line]')) s.onclick = () => rest.includes(s.dataset.line) && pick(s.dataset.line, `[data-line="${s.dataset.line}"]`);

  const svg = el.querySelector('.lines');
  const top = Math.max(...[a, b, ...big, me].flatMap(y)), step = [100, 200, 250, 500, 1000, 2000, 5000].find((s) => top / s <= 5) ?? 10000;
  const draw = () => {
    const w = svg.clientWidth;
    if (!w) return;
    const small = w < 600, h = small ? 320 : 400, left = 46, right = small ? 122 : 150, max = Math.ceil(top / step) * step;
    const at = (v) => h - 28 - (v / max) * (h - 48), x = (i) => left + (i * (w - left - right)) / (years.length - 1);
    svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
    svg.style.height = `${h}px`;
    const path = (k, c, wide) => `<path d="M${y(k).map((v, i) => `${x(i).toFixed(1)} ${at(v).toFixed(1)}`).join('L')}" fill="none" stroke="${c}" stroke-width="${wide}" stroke-linejoin="round"/>`;
    // Names sit at the line ends, pushed apart where two would touch.
    const ends = [a, b, me].map((k) => ({ k, y: at(y(k).at(-1)) })).sort((p, q) => p.y - q.y);
    ends.forEach((e, i) => { if (i) e.y = Math.max(e.y, ends[i - 1].y + 38); });
    const over = ends.at(-1).y - (h - 40);
    if (over > 0) for (let i = ends.length - 1, to = h - 40; i >= 0; i--, to -= 38) ends[i].y = Math.min(ends[i].y, to);
    const gap = x(1) - x(0);
    svg.innerHTML = `${Array.from({ length: max / step + 1 }, (_, i) => i * step).map((v) => `<path d="M${left} ${at(v)}H${x(years.length - 1)}" stroke="#d6cabd"/><text x="${left - 8}" y="${at(v) + 5}" text-anchor="end">${num(v)}</text>`).join('')}
      ${years.map((v, i) => (small && i % 3 ? '' : `<text x="${x(i)}" y="${h - 6}" text-anchor="middle">${v}</text>`)).join('')}
      ${big.filter((k) => ![a, b, me].includes(k)).map((k) => path(k, quiet, 1.3)).join('')}${path(b, mid, 3)}${path(a, dark, 4)}${path(me, red, 3)}
      ${ends.map((e) => `<text x="${x(years.length - 1) + 10}" y="${e.y + 2}" class="end">${esc(name(e.k).length > 15 && small ? e.k : name(e.k))}<tspan x="${x(years.length - 1) + 10}" dy="16">${num(y(e.k).at(-1))}</tspan></text>`).join('')}
      ${years.map((v, i) => `<rect x="${x(i) - gap / 2}" y="0" width="${gap}" height="${h - 28}" fill="transparent" data-t="${esc(`${v}. ${[a, b, me].map((k) => `${name(k)}: ${num(y(k)[i])}`).join(', ')}`)}"/>`).join('')}`;
  };
  savable(el, atlas, 'ten-years-of-trials', () => ({
    title: told, sub: `Drug and biologic trials started each year with a site in the country, ${years[0]} to ${years.at(-1)}`, high: 470, source: `ClinicalTrials.gov, data as of ${asOf(atlas, ['ctgov'])}.`,
    note: `A trial in several countries counts in each. Grey lines are the other countries with at least ${least} starts from ${years[0]} to ${years[2]}. Late registration can still raise the latest years. ClinicalTrials.gov leans towards the US and misses trials listed only on other registers.`,
    draw: (c, x0, y0, w) => {
      const max = Math.ceil(top / step) * step, left = x0 + 58, wide = w - 58 - 180, up = (v) => y0 + 430 - (v / max) * 410, x = (i) => left + (i * wide) / (years.length - 1);
      c.font = font(16);
      for (let v = 0; v <= max; v += step) { c.fillStyle = '#d6cabd'; c.fillRect(left, up(v), wide, 1); c.fillStyle = GREY; c.textAlign = 'right'; c.fillText(num(v), left - 10, up(v) + 5); }
      c.textAlign = 'center';
      years.forEach((v, i) => c.fillText(v, x(i), y0 + 458));
      const path = (k, colour, thick) => { c.beginPath(); y(k).forEach((v, i) => c[i ? 'lineTo' : 'moveTo'](x(i), up(v))); c.strokeStyle = colour; c.lineWidth = thick; c.lineJoin = 'round'; c.stroke(); };
      for (const k of big) if (![a, b, me].includes(k)) path(k, quiet, 1.5);
      path(b, mid, 3.5); path(a, dark, 4.5); path(me, red, 3.5);
      const ends = [a, b, me].map((k) => ({ k, at: up(y(k).at(-1)) })).sort((p, q) => p.at - q.at);
      ends.forEach((e, i) => { if (i) e.at = Math.max(e.at, ends[i - 1].at + 44); });
      c.textAlign = 'left'; c.fillStyle = INK;
      const low = Math.max(0, ends.at(-1).at - (y0 + 415));
      for (const e of ends) { c.font = font(18, 700); c.fillText(name(e.k), x(years.length - 1) + 12, e.at - low + 2, 168); c.font = font(18); c.fillText(num(y(e.k).at(-1)), x(years.length - 1) + 12, e.at - low + 22); }
    },
  }));

  let was = 0;
  new ResizeObserver(() => { if (svg.clientWidth !== was) { was = svg.clientWidth; draw(); } }).observe(svg);
}

export function renderCharts(el, atlas, { off, line }, { products, onBack, onOff, onLine, onModality }) {
  el.innerHTML = `<div class="wide"><button id="back">Back</button><h2>Charts</h2>
    <p>Three questions across countries, each drawn from the same records as the rest of the atlas. None is a score or a ranking.</p>
    <section><h3>Tested here, made where?</h3><div id="gaps"></div></section>
    <section><h3>What if one country stopped making?</h3><div id="without"><p role="status">Loading…</p></div></section>
    <section><h3>Ten years of trials</h3><div id="decade"></div></section></div>`;
  el.querySelector('#back').onclick = onBack;
  hover(el.firstElementChild);
  gaps(el.querySelector('#gaps'), atlas, onModality);
  const box = el.querySelector('#without');
  decade(el.querySelector('#decade'), atlas, line, onLine);
  products().then((found) => { if (found.length) without(box, atlas, found, off, onOff); else box.innerHTML = '<p>No product list in this data build.</p>'; })
    .catch(() => { box.innerHTML = '<p role="status">The product list did not load. Check your connection and open the page again.</p>'; });
}
