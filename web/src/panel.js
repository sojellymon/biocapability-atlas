const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (ch) => `&#${ch.charCodeAt(0)};`);
// 2026-12-31 -> 31 Dec 2026; 2026-12 -> Dec 2026; anything else is left alone
export const day = (s) => {
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?$/.exec(s ?? '');
  return m ? new Date(Date.UTC(m[1], m[2] - 1, m[3] ?? 1)).toLocaleDateString('en-GB', { day: m[3] ? 'numeric' : undefined, month: 'short', year: 'numeric', timeZone: 'UTC' }) : (s ?? '');
};
const PHASES = { EARLY_PHASE1: 'Early phase 1', PHASE1: 'Phase 1', PHASE2: 'Phase 2', PHASE3: 'Phase 3', PHASE4: 'Phase 4', NA: 'No phase given' };

const chip = (tax, tier, key, shared) => {
  const inner = `<i></i>${esc(tier === 'NA' ? 'Not assessed' : tax.tiers[tier].label)}${shared ? ', EU-wide' : ''}`;
  return key ? `<button class="chip ${tier}" data-key="${esc(key)}" aria-expanded="false">${inner}</button>` : `<span class="chip ${tier}">${inner}</span>`;
};

// Rows with evidence make the table; trial-only rows and untouched axes fold away but stay named.
function matrix(atlas, c, dimension, items, axes) {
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
    return `<td>${x ? chip(tax, x.tier, `${dimension}/${i}/${a}`, x.shared) : '<span class="muted">Not assessed</span>'}</td>`;
  }).join('')}<td>${band(i)}</td></tr>`).join('');
  return `${assessed.length ? `<div class="scroll"><table class="cells"><thead><tr><th scope="col">${what}</th>${shown.map((a) => `<th scope="col">${esc(axes[a])}</th>`).join('')}<th scope="col">Research activity</th></tr></thead><tbody>${body}</tbody></table></div>
      ${hidden.length ? `<p class="muted">Not assessed for any ${what.toLowerCase()}: ${hidden.map((a) => esc(axes[a])).join(', ')}.</p>` : ''}`
    : `<p>Not assessed for any ${what.toLowerCase()} yet.</p>`}
    ${researched.length ? `<details><summary>${researched.length} ${assessed.length ? 'more ' : ''}with trials only, not assessed</summary><table><thead><tr><th scope="col">${what}</th><th scope="col">Research activity</th></tr></thead><tbody>${researched.map((i) => `<tr><th scope="row">${esc(items[i].label)}</th><td>${band(i)}</td></tr>`).join('')}</tbody></table></details>` : ''}
    ${rest.length ? `<details><summary class="muted">${rest.length === all.length ? `All ${rest.length}` : `${rest.length} more`} with nothing recorded yet</summary><p class="muted">${rest.map((i) => esc(items[i].label)).join(', ')}</p></details>` : ''}`;
}

// How often the keyword tags miss a trial, from the last check (docs/scoring.md)
const missed = (check) => {
  if (!check) return '';
  const pct = ({ right, missed: m }) => Math.round((100 * m) / (right + m));
  return ` In a check of ${check.trials} trials on ${day(check.date)}, almost every tag was right but ${pct(check.areas)}% of area tags and ${pct(check.modalities)}% of modality tags were missed, so read the counts as low.`;
};

function bars(counts, label, total, order) {
  const list = Object.entries(counts).sort(order ? (a, b) => order.indexOf(a[0]) - order.indexOf(b[0]) : (a, b) => b[1] - a[1]);
  if (!list.length) return '<p class="muted">None matched.</p>';
  return list.map(([k, n]) => `<div class="bar"><span>${esc(label(k))}</span><b style="width:${(100 * n) / total}%"></b><span>${n.toLocaleString('en-GB')}</span></div>`).join('');
}

export function renderPanel(el, atlas, iso3, onClose) {
  const c = atlas.countries[iso3];
  const { taxonomy: tax, sources } = atlas;
  const link = (id) => `<a href="${esc(sources[id].url)}" target="_blank" rel="noopener">${esc(sources[id].name)}</a>`;
  const reg = c.regulatory.map((r) => `<div class="reg"><strong>${r.status === 'WLA' ? 'WHO-Listed Authority' : `WHO maturity level ${esc(r.status.slice(2))}`}: ${esc(r.authority)}</strong>
    ${esc(r.scope)}<div class="muted">Announced ${esc(day(r.listed))}.${r.note ? ` ${esc(r.note)}.` : ''}</div></div>`).join('');
  const t = c.trials;
  const others = t?.other ? ` Not counted above: ${t.other.toLocaleString('en-GB')} open trial${t.other === 1 ? '' : 's'} of devices, surgery, behaviour and other non-drug interventions.` : '';
  const used = new Set([...c.regulatory.map((r) => r.source_id), ...Object.values(c.cells ?? {}).flatMap((x) => x.evidence.map((e) => e.source_id)), ...(t ? ['ctgov'] : []), ...(c.uhc ? ['who_uhc'] : []), ...(sources.fda_decrs?.data_as_of ? ['fda_decrs'] : [])]);

  el.innerHTML = `<header><h2>${esc(c.name)}</h2><button id="close">Close</button></header>
    <h3>Regulator</h3>
    ${reg || '<p>On neither WHO list (WHO-Listed Authorities, or maturity levels 3 and 4).</p><p class="muted">WHO lists only the regulators it has assessed or designated. This is not a finding that the regulator is weak.</p>'}
    <p class="muted">This is an indicative picture built from public sources. It sharpens as sources are added and refreshed. Records are not individually checked by a person unless marked. Research activity counts open drug and biologic trials with a site here (in brackets); it shows neither manufacturing nor access to treatment.</p>
    <h3>Manufacturing</h3>
    ${matrix(atlas, c, 'modality', tax.modalities, tax.modality_axes)}
    ${sources.fda_decrs?.data_as_of ? `<p><strong>US-registered manufacturing sites: ${c.decrs ? c.decrs.sites.toLocaleString('en-GB') : 'none listed'}.</strong>${c.decrs ? ` ${c.decrs.api.toLocaleString('en-GB')} list API manufacture and ${c.decrs.other.toLocaleString('en-GB')} list other drug manufacture; a site can list both.` : ''}</p>
      <p class="muted">Sites registered with FDA to supply the US, human or animal drugs. Registration is not FDA approval and shows no modality. Sites serving only other markets are not in this list.</p>` : ''}
    <h3>Treatment</h3>
    ${matrix(atlas, c, 'treatment', tax.areas, tax.treatment_axes)}
    <div class="key">${['T1', 'T2', 'T3', 'T0', 'NA'].map((k) => chip(tax, k)).join('')}</div>
    <h3>Clinical trials</h3>
    ${t?.total ? `<p>${t.total.toLocaleString('en-GB')} open drug and biologic trials list a site here. ${t.recruiting.toLocaleString('en-GB')} are recruiting${t.industry == null ? '' : ` and ${t.industry.toLocaleString('en-GB')} (${Math.round((100 * t.industry) / t.total)}%) are led by industry`}.</p>
      <details open><summary>By phase</summary>${bars(t.phase, (k) => PHASES[k] ?? k, t.total, Object.keys(PHASES))}</details>
      <details><summary>By therapeutic area</summary>${bars(t.area, (k) => tax.areas[k].label, t.total)}</details>
      <details><summary>By modality</summary>${bars(t.modality, (k) => tax.modalities[k].label, t.total)}</details>
      <p class="muted">ClinicalTrials.gov only. Area and modality are keyword matches: a trial can fall in several or none.${missed(tax.tag_check)} A trial site does not show local manufacturing.${others}</p>`
      : `<p class="muted">${sources.ctgov.data_as_of ? `No open drug or biologic trials listed on ClinicalTrials.gov.${others}` : 'Arrives with the first data refresh.'}</p>`}
    ${c.uhc ? `<h3>Health system context</h3><p>WHO service coverage index: ${c.uhc.value} out of 100 (${c.uhc.year}).</p>` : ''}
    <h3>Sources</h3>
    ${used.size ? `<table><thead><tr><th>Source</th><th>Data as of</th></tr></thead><tbody>${[...used].map((id) => `<tr><td>${link(id)}</td><td>${esc(day(sources[id].data_as_of))}</td></tr>`).join('')}</tbody></table>` : '<p class="muted">No source covers this country yet.</p>'}`;

  el.hidden = false;
  el.scrollTop = 0;
  el.querySelector('#close').onclick = onClose;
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
        ${x.evidence.length ? `<ul>${x.evidence.map((e) => `<li>${esc(e.summary)} <a href="${esc(e.record_url)}" target="_blank" rel="noopener">Record</a>
          <div class="muted">${e.record_date ? `Dated ${esc(day(e.record_date))}${e.lapsed ? ', past its shelf life' : ''}` : 'Undated'}. ${{ official: 'Official record', proxy: 'Indirect evidence', announcement: 'Announcement' }[e.evidence_class]}.${e.reviewed_on ? ` Checked by a person ${esc(day(e.reviewed_on))}.` : ''}</div></li>`).join('')}</ul>` : `<p>Searched ${esc(day(x.searched_on))}; nothing found.</p>`}</td>`;
      row.after(detail);
      b.setAttribute('aria-expanded', 'true');
      detail.scrollIntoView({ block: 'nearest' });
    };
  }
}
export { esc };
