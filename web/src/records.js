// The records and counts behind a country's profile. They sit folded away on its full page.
import { day, esc, reportLink, stagesOf } from './text.js';

export const PHASES = { EARLY_PHASE1: 'Early phase 1', PHASE1: 'Phase 1', PHASE2: 'Phase 2', PHASE3: 'Phase 3', PHASE4: 'Phase 4', NA: 'No phase given' };

export const chip = (tax, tier, key, shared) => {
  const inner = `<i></i>${esc(tier === 'NA' ? 'Not assessed' : tax.tiers[tier].label)}${shared ? ', EU-wide' : ''}`;
  return key ? `<button class="chip ${tier}" data-key="${esc(key)}" aria-expanded="false">${inner}</button>` : `<span class="chip ${tier}">${inner}</span>`;
};

// The terms of art, folded under whatever uses them.
export const STAGES = 'DS is drug substance: the active ingredient, in bulk. DP is drug product: the finished, filled medicine. Clinical means made for trials, commercial means made for sale.';
const QUESTIONS = 'Approved means a regulator has authorised medicines. Available means records show medicines in use or in supply. Deliverable means records show services carried out, such as dialysis or surgery. Evidence for one says nothing about the others.';
export function terms(tax, dimension) {
  return `<details class="terms"><summary>What the terms mean</summary>${dimension === 'modality' ? `<p>${STAGES}</p>` : `<p>${QUESTIONS}</p>`}
    <dl>${Object.values(tax.tiers).map((t) => `<dt>${esc(t.label)}</dt><dd>${esc(t.meaning)}.</dd>`).join('')}</dl></details>`;
}

// Rows with evidence make the table; trial-only rows and untouched axes fold away but stay named.
export function matrix(atlas, c, dimension, items, axes) {
  const tax = atlas.taxonomy;
  const cell = (item, axis) => c.cells?.[`${dimension}/${item}/${axis}`];
  const all = Object.keys(items);
  const trials = (i) => c.activity?.[`${dimension}/${i}`];
  const band = (i) => (trials(i) ? `${esc(tax.activity_bands[trials(i).band].label)} <span class="muted">(${trials(i).trials.toLocaleString('en-GB')})</span>`
    : `<span class="muted">${dimension === 'modality' && !items[i].tracked ? 'Not tracked' : 'None listed'}</span>`);
  const assessed = all.filter((i) => Object.keys(axes).some((a) => cell(i, a)));
  const researched = all.filter((i) => !assessed.includes(i) && trials(i));
  const rest = all.filter((i) => !assessed.includes(i) && !trials(i));
  const shown = Object.keys(axes).filter((a) => assessed.some((i) => cell(i, a)));
  const hidden = Object.keys(axes).filter((a) => !shown.includes(a));
  const what = dimension === 'modality' ? 'Modality' : 'Area';
  const body = assessed.map((i) => `<tr><th scope="row">${esc(items[i].label)}</th>${shown.map((a) => {
    const x = cell(i, a);
    return `<td>${x ? chip(tax, x.tier, `${dimension}/${i}/${a}`, x.shared) : `<span class="muted">${a in stagesOf(tax, dimension, i) ? 'Not assessed' : 'Does not apply'}</span>`}</td>`;
  }).join('')}<td>${band(i)}</td></tr>`).join('');
  return `${assessed.length ? `<div class="scroll"><table class="cells"><thead><tr><th scope="col">${what}</th>${shown.map((a) => `<th scope="col">${esc(axes[a])}</th>`).join('')}<th scope="col">Research activity</th></tr></thead><tbody>${body}</tbody></table></div>
      ${hidden.length ? `<p class="muted">Not assessed for any ${what.toLowerCase()}: ${hidden.map((a) => esc(axes[a])).join(', ')}.</p>` : ''}`
    : `<p>Not assessed for any ${what.toLowerCase()} yet.</p>`}
    ${researched.length ? `<details><summary>${researched.length} ${assessed.length ? 'more ' : ''}with trials only, not assessed</summary><table><thead><tr><th scope="col">${what}</th><th scope="col">Research activity</th></tr></thead><tbody>${researched.map((i) => `<tr><th scope="row">${esc(items[i].label)}</th><td>${band(i)}</td></tr>`).join('')}</tbody></table></details>` : ''}
    ${rest.length ? `<details><summary class="muted">${rest.length === all.length ? `All ${rest.length}` : `${rest.length} more`} with nothing recorded yet</summary><p class="muted">${rest.map((i) => esc(items[i].label)).join(', ')}</p></details>` : ''}`;
}

// How often the keyword tags miss a trial, from the last check (docs/scoring.md)
export const missed = (check) => {
  if (!check) return '';
  const pct = ({ right, missed: m }) => Math.round((100 * m) / (right + m));
  return ` In a check of ${check.trials} trials on ${day(check.date)}, almost every tag was right but ${pct(check.areas)}% of area tags and ${pct(check.modalities)}% of modality tags were missed, so read the counts as low.`;
};

export function bars(counts, label, total, order) {
  const list = Object.entries(counts).sort(order ? (a, b) => order.indexOf(a[0]) - order.indexOf(b[0]) : (a, b) => b[1] - a[1]);
  if (!list.length) return '<p class="muted">None matched.</p>';
  return list.map(([k, n]) => `<div class="bar"><span>${esc(label(k))}</span><b style="width:${(100 * n) / total}%"></b><span>${n.toLocaleString('en-GB')}</span></div>`).join('');
}

// A study comes out years after the care it describes, so show both.
const covers = ({ years }) => {
  if (years === undefined) return '';
  if (!years) return ' Years covered not stated here.';
  const [first, last] = years;
  return ` Covers ${last === null ? `${first} onwards` : first === last ? first : `${first} to ${last}`}.`;
};

// The records behind one entry, or what the lack of them means.
const FEW = 2; // with more than one left over, the rest fold away
export function recordList(tax, x, where) {
  if (!x.evidence.length) return `<p>Searched ${esc(day(x.searched_on))}; nothing found. This is not proof of absence.</p>`;
  const list = (some) => `<ul>${some.map((e) => `<li>${esc(e.summary)} <a href="${esc(e.record_url)}" target="_blank" rel="noopener">Record</a>
          <div class="muted">${e.record_date ? `${e.years === undefined ? 'Dated' : 'Published'} ${esc(day(e.record_date))}${e.lapsed ? ', past its shelf life' : ''}` : 'Undated'}.${covers(e)} ${{ official: 'Official record', proxy: 'Indirect evidence', announcement: 'Announcement' }[e.evidence_class]}.${e.reviewed_on ? ` Checked by a person ${esc(day(e.reviewed_on))}.` : ''} ${reportLink(where, [`Record: ${e.record_url}`, `Says: ${e.summary}`])}</div></li>`).join('')}</ul>`;
  if (x.evidence.length <= FEW + 1) return list(x.evidence);
  return `${list(x.evidence.slice(0, FEW))}<details><summary>${x.evidence.length - FEW} more records</summary>${list(x.evidence.slice(FEW))}</details>`;
}

// A tier opens its records in the row below.
export function openRecords(el, atlas, c) {
  const { taxonomy: tax } = atlas;
  for (const b of el.querySelectorAll('button.chip')) {
    b.onclick = () => {
      const wasOpen = b.getAttribute('aria-expanded') === 'true';
      el.querySelector('tr.evidence')?.remove();
      el.querySelectorAll('button.chip').forEach((o) => o.setAttribute('aria-expanded', 'false'));
      if (wasOpen) return;
      const row = b.closest('tr');
      const x = c.cells[b.dataset.key];
      const [dim, item, axis] = b.dataset.key.split('/');
      const items = dim === 'modality' ? tax.modalities : tax.areas;
      const axes = dim === 'modality' ? tax.modality_axes : tax.treatment_axes;
      const detail = document.createElement('tr');
      detail.className = 'evidence';
      detail.innerHTML = `<td colspan="${row.cells.length}"><strong>${esc(items[item].label)}, ${esc(axes[axis])}: ${esc(tax.tiers[x.tier].label)}</strong>
        <div class="muted">${esc(tax.tiers[x.tier].meaning)}.${x.confidence ? ` Confidence: ${x.confidence.toLowerCase()}.` : ''}</div>
        ${recordList(tax, x, `${c.name}, ${items[item].label}, ${axes[axis]}`)}</td>`;
      row.after(detail);
      b.setAttribute('aria-expanded', 'true');
      detail.scrollIntoView({ block: 'nearest' });
    };
  }
}
