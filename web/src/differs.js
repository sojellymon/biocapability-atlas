// The top of a comparison: what the countries share in one line, then where they part. No measure is combined and no country placed.
import { held, WORDS } from './glance.js';
import { grades } from './grid.js';
import { asOf } from './profile.js';
import { marked } from './strips.js';
import { doubt, esc, stagesOf } from './text.js';
import { list, upper } from './visuals.js';

// `table` is the comparison's own, so these rows read like the ones below them.
export function differs(atlas, picked, table) {
  const { taxonomy: tax } = atlas, all = picked.map((k) => atlas.countries[k]), both = all.length === 2 ? 'both' : `all ${['', '', '', 'three'][all.length]}`;
  const facts = [
    ['Overview band', (c) => (tax.overview?.bands[c.overview?.band] ? `${tax.overview.bands[c.overview.band]}${doubt(c.overview)}` : 'Not enough evidence'), (t) => (t === 'Not enough evidence' ? 'not enough evidence for a band' : `the ${t} band`)],
    ['Regulator', (c) => c.profile?.regulator.headline ?? 'Not on a WHO list', (t) => t],
    ['World Bank income group', (c) => (c.income ? upper(c.income.group) : 'Not classed'), (t) => (t === 'Not classed' ? 'no World Bank income group' : `${t.toLowerCase()} status`)],
  ].map(([label, get, say]) => ({ label, say, values: all.map(get) }));
  const alike = (f) => new Set(f.values).size === 1;
  const rows = Object.entries(tax.modalities).map(([m, { label }]) => ({ m, label, has: Object.keys(stagesOf(tax, 'modality', m)), g: all.map((c) => grades(c, m)) }))
    .map((r) => ({ ...r, on: r.g.filter((g) => held(g.ds) || held(g.dp)).length }));
  const every = rows.filter((r) => r.on === all.length), none = rows.filter((r) => !r.on), some = rows.filter((r) => r.on && r.on < all.length);
  const same = [...facts.filter(alike).map((f) => f.say(f.values[0])), ...(every.length ? [`a manufacturing record in ${every.length === rows.length ? `all ${rows.length}` : `${every.length} of ${rows.length}`} modalities`] : []), ...(none.length ? [`no manufacturing record held in ${none.length}`] : [])];
  const cell = (g, has) => ['ds', 'dp'].filter((s) => has.some((a) => a.endsWith(s)) && g[s]).map((s) => `<span class="grade ${g[s][1]}">${s.toUpperCase()} ${WORDS[g[s][1]].toLowerCase()}</span>`).join(' ') || '<span class="muted">Not assessed</span>';
  const apart = facts.filter((f) => !alike(f)).map((f) => [f.label, ...f.values.map(esc)]);
  const sources = [...new Set(all.flatMap((c) => Object.entries(c.cells ?? {}).filter(([k]) => k.startsWith('modality/')).flatMap(([, x]) => x.sources ?? (x.evidence ?? []).map((e) => e.source_id))))];
  return `<section class="differs"><h3>What differs</h3>
    ${same.length ? `<p><b>The same for ${both}:</b> ${esc(list(same))}.</p>` : ''}
    ${marked(atlas, picked)}
    ${apart.length ? `<h4>Overall</h4>${table('Fact', apart)}` : ''}
    ${some.length ? `<h4>Modalities on record in some, not all</h4>${table('Modality', some.map((r) => [esc(r.label), ...r.g.map((g) => cell(g, r.has))]))}
    <p class="muted">DS is drug substance and DP is drug product, each at its best grade, clinical or commercial. “Not assessed” is a gap in this site, not a finding about the country.</p>` : ''}
    ${sources.length ? `<p class="cite">Manufacturing records: data as of ${esc(asOf(atlas, sources))}. The full tables below give the rest.</p>` : ''}</section>`;
}
