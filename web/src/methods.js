// How the atlas works, in plain words. Numbers come from the data file, so this page cannot drift from the rules.
import { STAGES } from './records.js';
import { day, DOWNLOAD, esc, moveText, reportLink } from './text.js';

const table = (heads, rows) => `<div class="scroll"><table><thead><tr>${heads.map((h) => `<th scope="col">${h}</th>`).join('')}</tr></thead><tbody>${rows.map(([first, ...rest]) => `<tr><th scope="row">${first}</th>${rest.map((x) => `<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;

function tags(check) {
  if (!check) return '';
  const row = (name, { right, wrong, missed }) => [name, right, wrong, missed, `${Math.round((100 * right) / (right + wrong))}%`, `${Math.round((100 * right) / (right + missed))}%`];
  return `<h4>How accurate the tags are</h4>
    <p>Claude, the AI that maintains this atlas, read ${check.trials} random trials on ${esc(day(check.date))} and compared its reading with the tags. No person has checked that reading, and the sample is too small to report each area or modality.</p>
    ${table(['Tags', 'Right', 'Wrong', 'Missed', 'Of tags given, right', 'Of tags due, found'], [row('Area', check.areas), row('Modality', check.modalities)])}
    <p>So the counts by area and modality are low, often because a trial names only a company code. Shares are safer to compare than counts.</p>`;
}

// Why bands moved, newest first. A move says what changed in the evidence, which is rarely the country itself.
function moves(names, countries, list) {
  if (!list?.length) return '';
  return `<h4>Bands that moved</h4><p>Checked at each monthly refresh. Most moves come from finding more evidence, not from a change in the country.</p>
    <details><summary>${list.length} move${list.length === 1 ? '' : 's'} in the last two years</summary>${table(['Country', 'What happened'], list.map((m) => [esc(countries[m.iso3]?.name ?? m.iso3), esc(moveText(names, m))]))}</details>`;
}

function bands({ taxonomy: tax, countries, band_moves }) {
  const o = tax.overview;
  if (!o) return '';
  const held = Object.values(countries).map((c) => c.overview).filter((x) => x && x.band !== null);
  const banded = held.length, unsure = held.filter((x) => x.provisional).length, edge = held.filter((x) => x.borderline).length, relies = held.filter((x) => x.relies || x.without_searches !== undefined).length;
  const from = (list, unit = '') => list.map((x) => `${x.toLocaleString('en-GB')}${unit}`).join(', ');
  const s = o.steps;
  return `<h3>How the overview bands work</h3>
    <p>The Overview map puts countries into five broad bands: ${esc(new Intl.ListFormat('en-GB').format([...o.bands].reverse()))}. Four themes count, and each is marked in steps from very low to very high.</p>
    ${table(['Theme', 'Counts for', 'What sets the step'], [
      [esc(o.labels.research), `${o.weights.research}%`, `Open drug and biologic trials (steps from ${from(s.trials)}) and research articles on the modalities tracked (steps from ${from(s.articles)}), averaged`],
      [esc(o.labels.manufacturing), `${o.weights.manufacturing}%`, `The higher of two: modalities with manufacturing records (steps from ${from(s.modalities)}, where a modality resting only on signals counts half) and US-registered sites (steps from ${from(s.sites)})`],
      [esc(o.labels.regulator), `${o.weights.regulator}%`, 'WHO-Listed Authority or maturity level 4: very high. Maturity level 3: high. On the transitional list only, or not listed: left out, not marked down'],
      [esc(o.labels.health), `${o.weights.health}%`, `WHO’s service coverage index (steps from ${from(s.health)}). It covers health services in general, because records on treatment are still too uneven to compare`],
    ])}
    <ul>
      <li>A country needs at least ${tax.coverage_min_trials} open trials, or ${o.started_trials} started in the last ten full years, and some manufacturing evidence. Trials started only let a country qualify: its step still rests on trials open now. In EU and EEA countries, open trials found only on the EU’s register count towards the ${tax.coverage_min_trials}, but never raise a step, because other regions have no such source. Without both it shows as “Not enough evidence”, never as weak.</li>
      ${o.per_million ? `<li>Counts favour large countries, so trials, articles and US-registered sites are also marked per million people (trials from ${from(o.per_million.trials)}; articles from ${from(o.per_million.articles)}; sites from ${from(o.per_million.sites)}). Where that is higher, the step rises halfway towards it. It never lowers a step. Small countries that join many international trials gain most, and Taiwan gains nothing because the World Bank gives no population for it.</li>
      <li>Some countries have been searched by hand more than others. The band is worked out again using only manufacturing records from sources read the same way each time, and regulators’ own records still in date. A regulator’s record counts however it was found. ${relies} of the ${banded} banded countries would change band. Their records are kept, because they are genuine. The automated sources have a slant of their own: they favour makers that supply the US or global health programmes.</li>` : '<li>The steps measure size, so large countries tend to sit higher.</li>'}
      <li><strong>Provisional bands.</strong> ${unsure} of the ${banded} bands are labelled provisional. The band would change without the extra searching, or the country has too few open trials and qualifies on trials started over ten years.</li>
      <li><strong>Borderline bands.</strong> ${edge} more are labelled borderline. Their evidence is not in doubt for those reasons, but they sit so close to a cut-off that a small change in the figures or rules would move them. The weights and cut-offs are judgements, so read these as one band either side.</li>
      <li>Countries in one band are not placed in order. The article count can include an article under more than one modality.</li>
    </ul>${moves(o.bands, countries, band_moves)}`;
}

export function renderMethods(el, atlas, onBack) {
  const { taxonomy: tax, sources } = atlas;
  const rules = tax.profile_rules, shelf = tax.shelf_life_months;
  const names = { official: ['Official record', 'A regulator’s licence or certificate, an accreditor’s listing, or a health service’s own designation'], proxy: ['Indirect evidence', 'A survey, company filing or peer-reviewed paper. Trade figures never count'], announcement: ['Announcement', 'A press release or news report, or a planned facility'] };
  const live = Object.values(sources).filter((s) => s.data_as_of).sort((a, b) => a.name.localeCompare(b.name));
  el.innerHTML = `<div><button id="back">Back</button><h2>Methods and sources</h2>
    <p>The atlas shows what public sources say about each country’s pharma and biotech capability. It is a low-resolution picture that sharpens as sources are added. It shows evidence, not capability itself, and gives no scores or positions.</p>

    <h3>How evidence is graded</h3>
    <p>Each entry is one country, one modality or disease area, and one stage or question. Its grade is worked out from the records behind it.</p>
    ${table(['Grade', 'Meaning'], Object.values(tax.tiers).map((t) => [esc(t.label), `${esc(t.meaning)}.`]))}
    <p>${STAGES}</p>
    <p>“Not assessed” and “No public evidence” are different. The first means there is no record and no search by hand is logged, though an automatic scan may have looked and found nothing. The second means a search by hand found nothing, which is not proof of absence.</p>
    ${shelf ? table(['Kind of record', 'What counts', 'Shelf life'], Object.entries(names).filter(([k]) => shelf[k]).map(([k, [n, what]]) => [n, `${what}.`, `${shelf[k]} months`])) : ''}
    <p>Most records have not been checked by a person. Where one has, the record says so.</p>

    <h3>What is kept apart</h3>
    <ul>
      <li>Clinical trials show research activity. They never count as evidence of manufacturing or treatment.</li>
      <li>Approved, available and deliverable are separate questions. Evidence for one says nothing about the others.</li>
      <li>Trade shows goods crossing a border, not where they were made. It never counts as evidence, and its values are shown one country at a time so that they do not act as a ranking. The Modalities page also groups importing countries under their largest supplier, A to Z and without values.</li>
      <li>US-registered sites are counted, but registration names no modality and is not approval.</li>
      <li>EU-wide approvals are shared by 30 countries, so they are labelled and left out of a country’s own evidence.</li>
      <li>US approvals come from FDA’s own lists and count each active ingredient or combination once. EMA’s list counts each product, so the two totals cannot be compared. Vaccines, and cell and gene therapies, come from two further FDA lists and are shown as records of their own. Some therapies are on more than one list, so the figures should not be added up. Plasma products are only partly covered, and medicines sold only as generics are left out.</li>
      <li>Everything is at country level. No cities or site names are shown. Companies are named under a country only where a source names them as makers, and the names never change a grade or band.</li>
    </ul>

    <h3>How trials are counted</h3>
    <p>A trial counts if it is open on ClinicalTrials.gov, tests a drug or biologic, and lists a site in the country. A trial with sites in ten countries counts once in each. Keyword rules tag it by area and modality.</p>
    ${tags(tax.tag_check)}

    ${atlas.trade ? `<h3>How trade is shown</h3>
    <p>Trade figures come from BACI, which the French institute CEPII builds from customs reports to the UN. The two countries in a trade rarely report the same amount, so BACI weighs both and publishes one estimate. Either country’s own figure can be very different, above all for trading hubs such as Belgium and the Netherlands. Figures are yearly, and the latest year can still be revised.</p>
    <p>Customs codes do not match the modalities on this site. Only human vaccines have a code of their own. Oligonucleotides, viral vectors, gene therapies and fill-finish cannot be separated. Tonnes are left out where flows with a weight cover less than 95% of the value.</p>` : ''}

    ${rules ? `<h3>How the country profiles work</h3>
    <p>Fixed rules write every sentence, so two countries with the same data get the same words. Percentages need at least ${tax.coverage_min_trials} open trials. An area or modality stands out when it has at least ${rules.standout_trials} trials and ${rules.standout_times} times its usual share of trials, both against every country’s listings pooled and against the typical country in the region. A trend reads “No clear change” when chance alone could explain the difference.</p>
    <p>Rates are compared with the typical country in the region: the middle one when its countries are put in order, so a few very large countries do not set the mark. A region needs at least ${rules.region_countries ?? 5} countries with enough trials. Otherwise the comparison is worldwide. Trials per million people are also set beside the typical country in the same World Bank income group, because they differ more by income than by region.</p>` : ''}

    <h3>How well supported each heading is</h3>
    <p>Each heading in a country’s profile is marked well supported, partly supported or thin, with the reason. The mark rates the evidence, not the country: a strong country can have thin evidence here. It depends on the number of trials, whether a change is larger than chance, how many manufacturing entries rest on official or agreeing records, and how many disease areas have current records on availability or delivery. Approval lists do not count towards treatment, because approval is not access.</p>

    ${bands(atlas)}

    <h3 id="data">Download the data</h3>
    <p><a href="${DOWNLOAD}" download>Download the data</a> (a zip of five spreadsheets and a README): countries, graded entries, the records behind them, trade, and the sources. It holds every country, whatever filters are set on the table.</p>
    <ul>
      <li>The atlas’s own work, meaning its grades, bands, summaries and selection, is under <a href="https://creativecommons.org/licenses/by-nc/4.0/" target="_blank" rel="noopener">CC BY-NC 4.0</a>. Reuse it with credit, but not commercially.</li>
      <li>Facts and figures from the sources stay under each source’s own terms, which the download lists. Trade figures are from CEPII’s BACI, under the <a href="https://www.data.gouv.fr/pages/legal/licences/etalab-2-0" target="_blank" rel="noopener">Etalab Open Licence 2.0</a>.</li>
      <li>As we read them, WHO’s terms do not clearly let us pass on its data. Its service coverage index, treatment survey, routine treatment statistics, prequalification counts, inspection reports and lists of regulators are shown here but left out of the download. So are records from sources whose terms do not clearly let us pass them on.</li>
    </ul>

    <h3>Report a mistake or suggest a source</h3>
    <p>${reportLink('the atlas', [], 'Open an issue on GitHub')}. It is public and needs a free account. A link to a public record helps most.</p>

    <h3>Known bias</h3>
    <ul>
      <li>In the EU and EEA we also read the EU’s clinical trial register and count the open trials that ClinicalTrials.gov does not seem to list in that country. We look for shared numbers and matching titles, so a few duplicates may remain and a few separate trials may be dropped. The figure is shown on each country’s page and kept out of every other count.</li>
      <li>ClinicalTrials.gov leans towards the US. China, India and much of the Middle East and Africa will look thinner than they are.</li>
      <li>To show some of what it misses, we search the abstracts of papers from the last 24 months for numbers from 15 other trial registers. A paper counts when it reads as a trial and its title names a medicine. Claude read 100 of the matches, and 94 were medicine trials; no person has checked that reading. Trials that are running or never published stay unseen. The count is kept out of every band and rate.</li>
      <li>Japan’s page also counts medicine trials from its UMIN register that we could not match to ClinicalTrials.gov. The sponsor says what kind of trial it is. Claude read 60 of them, and 53 tested a medicine; no person has checked that reading. Generic titles can match the wrong trial, so some are left out by mistake. No other country has a matching source, so the count is kept out of every band, rate and trend.</li>
      <li>Australia’s and New Zealand’s pages do the same with their shared register, ANZCTR. Claude read 60 of the trials, and 52 tested a medicine; most of the rest tested supplements or devices. Titles that are only similar count as a match if the two trials start within a year of each other. On 80 trials whose numbers link the two registers, titles alone caught 68, so some duplicates will remain.</li>
      <li>South Korea’s page also shows how many medicine trials its regulator approved each year. Many are on ClinicalTrials.gov too, and nothing in the list links the two, so it stands as a separate total and is kept out of every band, rate and trend.</li>
      <li>Manufacturing evidence comes mostly from WHO’s prequalification lists, which favour makers that supply global health programmes. Large producers that do not take part are under-shown.</li>
      <li>FDA registration covers only sites that supply the US.</li>
      <li>WHO’s yearly figures cover infectious disease and childbirth in most countries. They show that a treatment is given, not how many people miss out.</li>
      <li>Much other treatment evidence is what governments told WHO about themselves in 2021. It is past its shelf life, so profiles count it apart from current records.</li>
      <li>Some regions have been searched in more depth than others, so more evidence can mean more searching.</li>
    </ul>

    ${atlas.changes?.length ? `<h3>What changed</h3><p>The latest change was on ${esc(day(atlas.changes[0].date))}.</p><details><summary>All ${atlas.changes.length} changes to the method</summary>${table(['Date', 'Change to the method'], atlas.changes.map((x) => [esc(day(x.date)), esc(x.change)]))}</details>` : ''}

    <h3>Sources in use</h3>
    <p>Automated sources refresh monthly. Curated records are reviewed quarterly.</p>
    <details><summary>All ${live.length} sources, with dates</summary>${table(['Source', 'Data as of'], live.map((s) => [`<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>`, esc(day(s.data_as_of))]))}</details>
  </div>`;
  el.querySelector('#back').onclick = onBack;
}
