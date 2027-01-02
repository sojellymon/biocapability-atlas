# Scoring

One cell is one country, one item and one axis.

- Manufacturing: 16 modalities by clinical DS, commercial DS, clinical DP, commercial DP. Small-molecule API has no drug product stage, and small-molecule drug product and sterile fill-finish have no drug substance stage (`stages` in `taxonomy.json`), which leaves 58 entries. The build rejects a record under a stage that does not apply, and the site says "Does not apply" there.
- Treatment: 14 therapeutic areas by approved, available, deliverable.

## Evidence classes

| Class | What counts | Shelf life |
|---|---|---|
| `official` | Regulator licence or GMP certificate, accreditor listing, or the health service's own designation | 36 months |
| `proxy` | Industry survey, company filing, peer-reviewed paper | 24 months |
| `announcement` | Press release, planned or unlicensed facility | 12 months |

The record must name the activity and place it in the country. A GMP certificate that does not state the modality is not official evidence for that modality. Where the modality or axis is inferred, class the row as `proxy`. One convention on stage: a manufacturing licence or GMP report counts as commercial unless it says the activity is for investigational products.

Trade figures are not evidence in any class. An export can be something made elsewhere and passed through, so it does not show manufacturing, and an import does not show that patients can get a medicine. The build rejects an evidence row that cites a trade source (`TRADE` in `pipelines/build.py`).

Nobody has to review a record. `reviewed_on` is an optional note that the owner has opened it. The panel shows it, and it does not change a tier.

## Tiers

| Tier | Label | Rule |
|---|---|---|
| T1 | Official record | At least one official record, dated and in shelf life |
| T2 | Likely | An official record past its shelf life, or two in-date records from different sources |
| T3 | Signal | Any other evidence: a single proxy or announcement, or undated or lapsed records |
| T0 | No public evidence | Logged in `searched.csv`, nothing found |
| NA | Not assessed | No record, and no search by hand logged. Where an automatic scan covers the entry, the sidebar says it found nothing (`scans` in `build.py`) |

Confidence is high for a T1 record up to 12 months old, medium for an older T1 and for T2, and low for T3.

Tiers are recalculated at each build, so evidence ages without anyone editing it. The panel marks records past their shelf life.

A published study is dated by when it came out, and its shelf life runs from then. The care it describes is often years older, so the panel also gives the years its summary states, or says that none are stated (`study_years` in `build.py`). The years do not change a tier.

Some official records are written by a connector, not by hand. EMA's list of centrally authorised medicines fills the approved axis for the 30 EU and EEA countries, with areas grouped by keyword from the disease terms EMA itself assigns. They stay `official` because the record names the disease. They are marked EU-wide and left out of the table's entry counts, because one shared authorisation says nothing particular to a country. The summary states how many are generics or biosimilars. FDA approvals fill the approved axis for the United States, as `official`. Drugs@FDA does not say what a medicine is for, so the area comes from keywords in the indications section of its FDA-approved label (see "US approvals" below). WHO's prequalification lists fill manufacturing cells: medicines and APIs as `official`, because the pages state the manufacturing sites, and vaccines as `proxy`, because they state only the maker's country or, failing that, its regulator's. WHO's pages for finished medicines also name the active-ingredient sites, which fill drug substance where WHO's own API list does not. Brazil's GMP certificates in date fill manufacturing cells as `official`, because each names the plant's country and the kind of product: chemical active ingredients, non-sterile medicines, sterile medicines (read as fill-finish) and radiopharmaceuticals. Anvisa certifies only plants that supply Brazil, so absence means nothing. Active-ingredient records carry the file's date. Finished-medicine records are dated June 2025, when that file last gained a certificate. A certificate that runs out drops at the next build. Ukraine's medicine register (`pipelines/ukraine.py`) fills manufacturing cells for every country that supplies Ukraine. They are `official` where it states a production step for the maker or is the active ingredient's own entry, and `proxy` where it names one maker and no step. Packing, testing, releasing batches and making only the diluent never count. The modality comes from the ATC code and the medicine's international name, and broad groups need two different medicines. Herbal and homeopathic products, and biologicals whose name does not give the type, are left out. Its entries cover the finished medicine, except those for active ingredients, so it never fills drug substance for a biologic. Claude wrote the step rules and checked samples of the Ukrainian text on 1 January 2027; no person has. Absence means only that no maker there supplies Ukraine. Moldova's medicine register (`pipelines/moldova.py`) works the same way for countries that supply Moldova, but never states a step. A medicine therefore counts only when one firm is listed, and every record is a `proxy`. Singapore's list of registered medicines (`pipelines/singapore_makers.py`) notes the role of many makers in brackets. Records are `official` where a production step is stated, such as filling or bulk manufacture, and `proxy` where a maker is the only one left once packers, sterilisers, testers and makers of diluents or intermediates are set aside. The list does not pair makers with countries, so a maker counts only when the product has one country, or when that firm's other products all give the same one. Azerbaijan's medicine register (`pipelines/azerbaijan.py`) never states a step, so as with Moldova a medicine counts only when one firm is listed, and every record is a `proxy`. Makers printed without a country are left out. The modality rules for both are in `pipelines/kinds.py`. Colombia's list of medicine codes (`pipelines/colombia_makers.py`) gives `official` records for Colombia alone. INVIMA licenses each product under a modality, and "fabricar" (make) is for products made there, which Decree 677 of 1995, article 14, contrasts with imported ones. Vaccines, antisera and blood products are left out, because the list gives their type too loosely. The list gives no country for makers of imported products. Claude read every kind of role note on 1 January 2027; no person has. EMA product information fills commercial drug substance as `official`, because Annex II names each maker of a biological active substance and its country. The modality comes from the substance name. A viral vector for in vivo gene therapy fills both of those rows. Sites that only release batches do not count. FDA drug labels fill manufacturing cells as `proxy`: "Made in" or "Manufactured in" a country is read as drug product, "Product of" as drug substance, and the modality comes from the medicine's generic name. Broad groups (small molecules and fill-finish) need at least two different medicines, so one stray phrase does not make a cell. Georgia and Jersey are left out because the names are ambiguous. The makers listed on US labels fill manufacturing cells as `proxy` too (`us_label_evidence` in `build.py`), using DailyMed's labels and the country in FDA's registrations file. "Manufacture" is read as drug product and "API manufacture" as drug substance. Left out: drug substance for radiopharmaceuticals and antibody-drug conjugates, where the listed firm often makes only a precursor or the attached small molecule; recombinant products from the plasma group; and water, blood-bag fluids and one kit. Both readings use the same US labels, so they count as one source (`SAME_ORIGIN`) and cannot make a cell Likely between them. WHO's NCD Country Capacity Survey fills treatment cells as `proxy`, because governments report on themselves and the area is inferred from the medicine or service asked about. Medicines count as available and services as deliverable. The survey gives only a year, so records are dated 31 December of that year. A "No" is quoted beside a "Yes" in the same cell and never creates a cell on its own, so such a cell still reads "Not assessed". WHO's routine statistics (`pipelines/who_stats.py`) fill infectious disease and maternal cells as `proxy`. People on medicines for HIV, malaria or hepatitis count as available; vaccination, treatment of drug-resistant tuberculosis and births with skilled staff count as deliverable. Each record gives the latest figure of the last five years, dated 31 December of its year. A figure above zero shows the treatment is given, and the grade does not depend on its size. Figures WHO marks as modelled or credits to another body are left out, apart from the WHO and UNICEF vaccination estimates. All of them share one source id, so together they never make a cell more than a Signal. Eurostat's counts of operations (`pipelines/eurostat.py`) fill deliverable cells in Europe as `proxy`, dated the same way: cataract surgery for ophthalmology, coronary angioplasty and bypass for cardiovascular, stem cell transplants for haematological cancers, total mastectomy for solid tumours, gallbladder removal for gastrointestinal and hepatic, and caesarean sections for maternal. The area is inferred from the operation, and the grade does not depend on the number. OECD health statistics (`pipelines/oecd.py`) work the same way. Operations fill deliverable cells only where Eurostat has no figures for the country, because both print the same national return. Daily doses used fill available cells: diabetes medicines for metabolic, heart and circulation medicines for cardiovascular, antidepressants for mental health, asthma and COPD medicines for respiratory, dementia medicines for neurology, antibiotics for infectious disease, and ulcer and reflux medicines for gastrointestinal and hepatic.

### US approvals

`pipelines/fda_approvals.py` counts active ingredients, or fixed combinations, that have a brand or biologic application still marketed on prescription. Biosimilars count with their reference product. EMA's list counts products, so the two totals are not comparable.

- **Missing:** medicines now sold only as generics. Drugs@FDA leaves out everything licensed by FDA's biologics centre (CBER). Its plasma products count only where openFDA has a label for them.
- **Vaccines, and cell and gene therapies**, come from two lists on FDA's website (`pipelines/fda_biologics.py`) and make records of their own. Every vaccine counts under infectious disease, and the list keeps some no longer sold. A therapy's area comes from its openFDA label or, where there is none, its page on FDA's site. Claude read all 56 uses on 31 December 2026 and corrected the rules to match; no person has checked. Therapies with no matching area, such as cord blood for transplants, burns or hearing loss, count in the total only. Some therapies also have an openFDA label and so are in the first count too: never add the counts up.
- **Only the United States gets the record.** US territories are not filled in.
- **Tag accuracy, checked 31 December 2026.** Claude read the start of the label text for 100 random medicines not used to write the rules. Of 116 area tags, 105 were right and 11 wrong, and 11 were missed: about nine in ten on both counts. No person has checked that reading. One rule was fixed afterwards. Wrong tags mostly come from a condition that describes the patient, not the use. Every area holds more than 60 medicines, so such errors change a count, not a grade.

### National approvals placed by ATC code

`pipelines/national_approvals.py` reads regulators outside the EU and US that publish an ATC code for each medicine. ATC is WHO's classification: the first characters give the body system or type of treatment, and all seven name one active ingredient or fixed combination. `pipelines/atc.py` turns the code into our areas.

- **What counts:** each full code once, however many products carry it. Generics and medicines sold without a prescription are included, unlike the US count. Never compare totals between regulators.
- **Class:** `official`. The regulator's own record gives both the approval and the code. The step from code to area is ours, and the summary says so.
- **Not placed:** broad groups that do not point to one disease, such as painkillers, steroids and older chemotherapy used for many cancers. Short codes that name only a group are left out. So a count is a floor, and an area can be missing while medicines for it are approved.
- **Main use only:** a code gives one use. A medicine approved for several diseases is mostly counted under the first.
- **Accuracy, checked 31 December 2026 against EMA**, whose list gives both a code and disease terms. For 828 codes the rules made 563 placements, and EMA's terms agreed with 503. Of the other 60, 24 are placed as rare diseases, mostly ones our keywords do not know, such as cystinosis. The rules missed 226 areas that EMA's terms give, mostly second uses. No person has checked the rules.
- **Canada:** Health Canada's Drug Product Database, products with status Approved or Marketed, for human use, radiopharmaceuticals included. Dormant products, not sold for 12 months, are left out.
- **Singapore:** the Health Sciences Authority's list of registered therapeutic products on data.gov.sg, which it updates every six months.
- **Colombia:** INVIMA's list of current medicine codes, products with a current registration and an active presentation, samples left out. Products whose registration is being renewed are on another list and are not counted. Medicine names are in Spanish.

- **Ukraine:** the Ministry of Health's State Register of Medicines, entries in force on the file's date, with early-terminated and homeopathic products left out. The Ministry says it updates the file once a quarter, but the newest in January 2027 is a year old.
- **Moldova:** the State Nomenclature of Medicines kept by its medicines agency, AMDM. Herbal and homeopathic products are left out. Names are in Latin or Romanian.
- **Azerbaijan:** the State Register of Medicines kept by the Ministry of Health, on the national open data portal. Homeopathic products and solvents are left out. The file held in January 2027 has no registration newer than July 2025, and that is the date shown.
- **Switzerland:** Swissmedic's open data on medicines, listed on opendata.swiss and rewritten daily. Human medicines with a full or temporary authorisation for the Swiss market count. Veterinary, export-only, suspended, herbal, homeopathic and other complementary products are left out. Names are the English ones the file gives for each ATC code.
- **South Korea:** HIRA, the national health insurance reviewer, lists every medicine with a Korean standard code, insured or not. Cancelled and export-only products are left out. A suspended medicine, such as ranitidine, still counts, because its approval stands. A few withdrawn products have no cancellation date in the file (4 of 57 sibutramine products on 30 November 2026), so a count can include some. Of the 1,213 codes placed, Canada and EMA do not name about 285; Claude read those against their Korean product names on 1 January 2027 and took out two that did not fit, in every country. Run by hand each quarter, because the portal refuses cloud connections.

### Brazil's approvals, placed by drug class

Anvisa's open data gives no ATC code, only a drug class in Portuguese. `pipelines/anvisa_classes.py` reads words in the class name. Active registrations count; homeopathic and low-risk products do not. Two salts of one ingredient count as two. **Cancer is left out**, because the class does not separate blood cancers from solid tumours, so those two areas stay "Not assessed" rather than guessed. Claude read every class name against its area on 31 December 2026 and corrected four rules; no person has checked.

### UK approvals, inferred from the ingredient

MHRA's lists of licences granted name the ingredient but no disease, class or code. `pipelines/uk_approvals.py` gives each ingredient the ATC codes Health Canada and EMA give it, and places it only in areas that all of its codes share. So timolol, used in the eye and for blood pressure, is not placed.

- **Class:** `proxy`, because the area is inferred. One such record reads "Signal".
- **What counts:** products with one active ingredient, granted since January 2014. Each ingredient counts once.
- **Missing:** older licences, EU-wide ones and combinations. That leaves out many newer medicines licensed through the EU before 2021.
- **May be out of date:** the lists do not show later withdrawals. A record carries the date of the latest licence in its area.
- **Coverage on 31 December 2026:** the lines of 206 lists were read, 98% of them successfully.
- Run by hand each quarter, because reading the PDFs needs `pdftotext`.

### Japan's approvals, from the use PMDA states

PMDA publishes one PDF of new drugs approved since April 2004, with a sentence on what each approval is for. `pipelines/japan_approvals.py` reads the table and looks for each area's words in that sentence, as the US count does with labels.

- **Class:** `official`. The regulator's own list names the disease. Matching it to an area is ours, and the summary says so.
- **What counts:** new medicines and changes to approved ones, such as a new use or dose. Each active ingredient or combination counts once, with every use in the list. Fluids listed without their ingredients are left out.
- **Left out of the match:** brackets and sentences that only limit who may have the medicine, and a few phrases that name the setting, such as heart transplantation for a drug against rejection.
- **Missing:** generics, and uses approved only before April 2004. So a count is a floor.
- **May be out of date:** the list does not show later withdrawals. A record carries the date of the latest approval in its area.
- **Accuracy, checked 1 January 2027:** Claude read 100 placements drawn at random. Two were wrong because of a flaw in the eye-disease keywords, since fixed; one was wrong for another reason (filgrastim, counted under infection because its use mentions HIV). The opposite error is commoner: some uses are worded in ways the keywords miss, such as factor VIII deficiency for haemophilia. No person has checked the rules.
- Run by hand each quarter: PMDA bars automated downloads, so a person saves the PDF first. Never script pmda.go.jp.

## Evidence coverage

The globe's evidence coverage layer counts how many of four themes have data for a country. It measures how much is known, not how capable the country is, and it never feeds a tier.

| Theme | Has data when |
|---|---|
| Regulator | The country is on a WHO list, the transitional one included |
| Research | At least 20 open drug and biologic trials (`coverage_min_trials` in `taxonomy.json`), counting those only on the EU's register, or 20 started in the last ten full years (`started_trials`) |
| Manufacturing | At least one manufacturing record, or one US-registered site |
| Treatment | At least one treatment record; for EU and EEA countries this includes the shared EMA approvals |

## The five globe layers

Regulatory standing, drug and biologic trials, manufacturing evidence, treatment evidence, and evidence coverage. The manufacturing layer shows one modality at a time. Its "Any stage" view takes the highest tier across the four stages of that modality. Treatment has no such view, because approved, available and deliverable are separate questions. Other figures, such as US-registered sites and health service coverage, are in the country panel.

Regulatory standing has five steps: WHO-Listed Authority, maturity level 4, maturity level 3, transitional list only, and none. WHO's transitional list (`transitional.csv`) holds regulators recognised under its earlier schemes and not yet evaluated. It is shown as a label and never feeds a band. WHO says the list is valid until 31 March 2027, and the build ignores it after that date.

## Research activity

Each modality and therapeutic area also has a band for open drug and biologic trials with a site in the country: Low (1 to 9), Medium (10 to 99) or High (100 or more). The bands are fixed so that a country's band does not move because another country changed. They are set in `activity_bands` in `taxonomy.json`.

A trial counts if ClinicalTrials.gov lists at least one drug, biological, genetic or combination-product intervention. Other interventional trials (devices, surgery, behaviour, radiation alone, supplements) are totalled separately in the panel and feed no band.

This is the low-resolution layer. It covers most countries, updates itself, and shows clinical research only. It never feeds a tier or creates an evidence cell. Tags are keyword matches on the registry's condition and intervention names.

**Tag accuracy, checked 31 December 2026.** Claude read 100 randomly drawn drug and biologic trials that had not been used to write the rules, and compared its reading with the tags. No person has checked that reading.

| | Right | Wrong | Missed | Precision | Recall |
|---|---|---|---|---|---|
| Area tags | 77 | 0 | 14 | 100% | 85% |
| Modality tags | 32 | 1 | 15 | 97% | 68% |

So a tag that appears is usually right, but counts are too low, modality most of all: trials often list a company code (such as JS001) instead of the type of product. Compare countries on shares, not on exact counts. The sample is small and too thin to report each area or modality. A few rules were fixed after this check, so the figures describe the rules just before those fixes. They are kept in `tag_check` in `taxonomy.json`; measure again on new trials whenever the rules change much.

Conventions: stroke counts as cardiovascular, inflammatory bowel disease as immunology, and FDG scans are not counted as radiopharmaceuticals.

"Not tracked" means no keyword rule exists for that item. "None listed" means no matching trial.

## Overview bands

The Overview map groups countries into five broad bands: Leading, Strong, Established, Developing and Early. `pipelines/overview.py` works them out from `overview` in `taxonomy.json`. The combined value is never published: the site shows the band and the step on each theme, with no scores or positions.

| Theme | Weight | Step from 0 to 4 |
|---|---|---|
| R&D | 35 | The mean of two steps: open drug and biologic trials (20, 100, 500, 2,000) and OpenAlex articles on the tracked modalities (20, 100, 400, 1,500) |
| Manufacturing | 35 | The higher of two steps: modalities with the country's own records (0.5, 1.5, 3, 5) and US-registered sites (1, 10, 50, 150). A modality resting only on signals counts half |
| Regulator | 15 | WHO-Listed Authority or maturity level 4: 4. Maturity level 3: 3. The transitional list gives no step |
| Health service coverage | 15 | WHO's service coverage index: 1 below 40, then 2, 3 and 4 from 40, 60 and 80 |

The weighted mean of the steps is cut at 1.5, 2.0, 2.8 and 3.4.

- **Thin evidence is not weakness.** A country needs 20 open trials, or 20 started in the last ten full years, and one manufacturing record or US-registered site. Otherwise it shows as "Not enough evidence". A theme with no evidence is left out of the mean, not counted as zero, so a regulator that WHO has not listed does not pull a country down.
- **Trials started open the door, nothing more.** Ten years of starts (`started_trials`, from `trends.json`) show that a country's research has been seen, so few open trials is then a finding, not a gap. The step still rests on trials open now and articles, so the rule cannot lift a country that already had a band. A band that qualifies this way is always provisional. Added on 1 January 2027, when 79 of the 160 places with over a million people had no band for want of open trials.
- **The EU's register helps to show research, and never raises a step.** `ctis.py` counts open trials that an EU or EEA country's regulator authorised and that could not be found open there on ClinicalTrials.gov. They count towards the 20 open trials, so a band that reaches 20 this way is not provisional for want of trials. They stay out of steps, rates and shares, because only Europe has this register and its countries would all gain. Trials are matched by number, then title, then by sharing 60% of a title's distinctive words. In a check of 400 trials with a known match whose titles differ, that last step caught about nine in ten. Trials the two registers disagree on are left out. So are the countries outside Europe that sponsors type in: on 1 January 2027 that list put 94 open trials in North Korea. Added on 1 January 2027.
- **Published trials from other registers feed nothing.** `published_trials.py` counts medicine trials that papers report under a number from another register. They depend on publishing, so they stay out of bands, steps, rates and shares, and show only as their own map and on profiles.
- **Japan's UMIN register feeds nothing.** `umin.py` counts medicine trials started in the last ten full years that were not found on ClinicalTrials.gov. No other country has a matching source, and Japan's 2018 law moved many trials to jRCT, so the count stays out of bands, steps, rates and trends.
- **The Australian New Zealand register feeds nothing.** `anzctr.py` counts the same thing for Australia and New Zealand, from a file saved by hand, and stays out of bands, steps, rates and trends for the same reason. For both registers, a title that is only similar counts as a match when the two trials start within a year of each other. Without that rule, generic titles such as "a single ascending dose study in healthy volunteers" matched the wrong trial. Claude read 25 of the 269 trials the rule brought back, and every one had been matched wrongly. On 80 trials with a known match, the rule cut those that titles catch from 75 to 68.
- **South Korea's trial approvals feed nothing.** `korea_trials.py` counts the medicine trials the regulator approved each year, with bioequivalence studies apart. Rows carry no ClinicalTrials.gov number, so overlap cannot be measured, and no other country has a matching source.
- **Trials stay out of manufacturing.** Site registrations count as sites and never name a modality.
- **Treatment records are not used.** Most are governments reporting on themselves, and some regions were searched much harder than others. WHO's index covers every country in the same way, but it describes health services in general, not access to particular medicines.
- **Size is allowed for, upwards only.** Trials, articles and sites are counts, which favour large countries. Each is also stepped per million people: trials 0.2, 5.4, 46, 88; articles 1.2, 4.6, 20, 43; sites 0.01, 0.6, 2.2, 3.8 (`per_million`). The floors were set on 31 December 2026 so that as many countries reach each one as reach the matching count floor. If the rate gives a higher step, the step becomes the mean of the two. It never falls. Applied both ways, the credit would move Germany, Japan and India down for being large. Small countries that join many multi-country trials gain most. Taiwan has no World Bank population, so it gets no credit.
- **Uneven searching is labelled, not corrected.** `rests_on_searching` works the band out again with only the manufacturing records from sources read the same way for every country: those marked `monthly automated` in `sources.csv`, plus EMA's and DailyMed's maker lists, which are run by hand each quarter (`READ_WHOLE`), and official records in date, however they were found. A regulator's own record is the strongest evidence held, so it is not treated as a product of extra searching (Sa'ad's decision, 1 January 2027). The cost is that countries searched harder can still gain more from it. Papers, company pages and news found by hand do not count here. If the band changes, `without_searches` holds the band it would have (null for none) and the sidebar says so. The records stay in, because dropping genuine ones would take away the band of several countries, and the automated sources favour makers that supply the US or global health programmes.
- **Provisional bands.** A band is labelled provisional when it changes without targeted searching (`without_searches`), or when the country qualifies on trials started rather than open.
- **Borderline bands.** A band that is not provisional but whose combined value is within 0.1 (`near`) of a cut-off is labelled borderline. Its evidence is not in doubt for those reasons; a small change would move it. Split from provisional on 1 January 2027, as Sa'ad decided. The margin catches every country whose band moved in more than a fifth of 2,000 runs with weights varied by up to 30% and cut-offs by up to 0.1. The sidebar names the neighbouring band, never the value, also when a provisional band is near a cut-off.
- **Moves are logged.** A pull request that changes evidence or rules runs `python pipelines/bands.py NAME`, with a name no other has, such as that of its evidence file. It writes the moves and the figures behind them to `data/refreshed/band_moves/NAME.json`, so pull requests open at the same time never edit the same lines. Never edit `data/refreshed/bands.json` by hand: only the monthly refresh writes it, folding those files in before it reads any source and again after. If two pull requests change the same country, the first counts and the next run logs the rest. Run the command again after bringing in a newer `main`. A move caused only by manufacturing records is called new evidence, not a change in the country. A change to the weights, floors or cut-offs is called a change of rules. The sidebar and the Methods page show the moves of the last two years. The first entries compare pull request 52 with 1 January 2027.
- **Articles can count twice.** The article count adds up modalities.
- **Puerto Rico has no band**, because FDA's register lists no sites for it separately from the US.
- **The weights and cuts are judgements.** Counting all four themes equally, or shifting weight between R&D and manufacturing, moves some countries by one band and none by two.

## Country profile

Every country gets the same seven questions in the same order. The country sidebar shows one headline and one line for each when "Show" is on Overview, and otherwise the details held on the chosen subject; the sentences, counts and records are on the full profile page. The profile opens with one screen (`web/src/glance.js`): the band, every modality's trials and best grades, trial starts by year and the largest trade partners. Each figure there is repeated below with its source. `pipelines/insight.py` writes the answers from fixed rules, so two countries with the same data get the same words. Nothing in a profile feeds a tier. It gives no overall score and compares a country with the typical one, never with a rank.

| Question | Enough data means |
|---|---|
| How is the regulator rated? | On a WHO list |
| What is researched, and by whom? | 20 open drug and biologic trials for any percentage; a count alone below that |
| What stands out? | 20 trials in all, then at least 10 trials in the area or modality, and 1.5 times both its average share and the typical country's share |
| Which way is research moving? | 20 trials started in the first three of the ten years |
| What is made here? | One manufacturing record or US-registered site |
| What can patients get? | One treatment record in date, or EU-wide approvals. Areas resting only on undated or lapsed records, such as WHO's 2021 survey, are counted apart as older evidence. The heading answers approved, available and deliverable apart, with no single count, because one count mostly showed which approval lists had been loaded |
| How sure are we? | Always answered |

### How well supported

Each heading says how far to trust it, in words. This rates the evidence held, never the country. It feeds no grade or band. `insight.support` sets it, and the last heading sums it up. The settings `well_trials` (100), `well_standout` (30) and `well_share` (0.5) are judgements, set on 1 January 2027.

| Heading | Well supported | Partly supported | Thin |
|---|---|---|---|
| Regulator | On a WHO list, because WHO is the source | | |
| Clinical research | 100 open trials | 20 to 99 | Fewer |
| Research focus | An area that stands out on 30 trials | Otherwise, because keyword tags miss trials | Fewer than 20 trials in all |
| Research trend | The change is larger than chance would explain | Chance could explain it | Too few trials |
| Manufacturing | At least 3 modalities, and half of those on record, are Official or Likely | Fewer, but at least one | Signals or site counts only |
| Treatment evidence | Official or Likely records on availability or delivery in half of the disease areas | Current records of any kind in half | Fewer. Approval lists do not count, because approval is not access |

A heading with nothing held has no rating.

Rates (industry share, phases, share with sites only here, trials per million, trend) are compared with the typical country: the median of the countries in the same region that have enough trials for that rate. Each country counts once, so China or the United States cannot set the mark. A region needs 5 such countries (`region_countries`); North America and South Asia have fewer, so they use the median worldwide. The comparison page always uses the worldwide median. Shares by area and modality are set against every country's listings pooled, where a trial in ten countries counts ten times, and also against the typical country's share in the region, or worldwide where the region has too few countries. The US and China supply about a third of the pooled listings, so the pooled test alone called ordinary regional patterns distinctive. "Stands out" is about the mix of a country's trials, not their number. The minimum is `coverage_min_trials`; the other thresholds are in `profile_rules` in `taxonomy.json`.

`income.py` adds a second comparison: trials per million people, the industry share and the share with sites only in the country, for the typical country in the same World Bank income group. The World Bank resets the groups every 1 July. They choose what a country is compared with and feed no tier or band.

### Trends

`pipelines/trends.py` counts drug and biologic trials by the year they started, for the last ten full years, whatever their status now except withdrawn. The profile compares the last three years with the first three, which needs 20 trials in the first three. A change reads "No clear change" when chance alone could explain it: the log of the ratio is less than 1.96 times its standard error, treating starts as independent counts. Starts can cluster, so a change that passes is still only likely, not proven. Recent years can still rise through late registration, and a change in registration habits can look like a change in research.

The same comparison is made twice more: for trials whose sites are all in the country, and for trials shared with other countries. Each needs 20 starts of its own in the first three years and passes the same test. One pooled figure can hide two stories: in the UK, trials run only there fell by more than half while shared trials barely moved. A trial with any site in a place the atlas cannot identify counts as shared. Sites say where a trial runs, not who leads it.

### In short

Each country opens with four points in the same order, written by `insight.conclusion`. They restate figures shown further down and add no score.

| Point | Rule |
|---|---|
| What it does | Modalities with an Official commercial drug substance record. Failing that, Official commercial drug product, then any manufacturing evidence, then US-registered sites. Up to four are named, small molecules last. With more than four Official ones, it gives the number and names the three that the fewest countries have such a record for (`insight.official`) |
| What is changing | Trials run only there and shared trials, each tested as under Trends. Otherwise all trials. It also says so when 90% or more are of one kind (`mostly_one_kind`) |
| What it depends on | Exports against imports by value, and the largest product group where one supplier provides at least half (`reliance_half`), if that group is at least 2% of pharma imports (`reliance_weight`) |
| How far to trust it | The headings that are well supported, and those that are thin |

A country with no data on any of the four themes gets one sentence saying the site holds too little.

### Largest suppliers

For a chosen country, `insight.reliance` gives the largest supplier's share of import value in each product group, and the share of the largest three, in the latest year. Groups with under $1 million of imports are left out (`reliance_imports`). A supplier whose own imports in the group are at least half its exports is marked as one that may pass on goods made elsewhere (`passes_on`). These are patterns in one year of customs records. They are not a measure of risk, feed no tier or band, and stay out of the shared file so no map or table can order countries by them. `insight.dependents` gives the same figures from the supplier's side: the countries that take at least half of a group's imports from the chosen one, in order of name. They show on that country's own page only and are never totalled or compared across suppliers.

### Published reasons

`data/curated/reasons/` holds published reasons for large changes in trial starts, one row per country and kind of trial. Each needs a live source, a link, a date and a summary that states the limits of the source. A row shows only while the data still shows that change clearly. The list is reviewed quarterly and is not complete: on 1 January 2027 a search found no published reason for the rises in Egypt, Türkiye, Pakistan or Australia. No reason feeds a tier or band.

### Per million people

Open trials are divided by the World Bank's latest mid-year population. The rate needs 20 trials, like any percentage. Small countries that join many multi-country trials will look high. Taiwan has no World Bank figure, so it has no rate.

## Modalities

`pipelines/modalities.py` answers up to five questions for each modality, by fixed rules. Trials are matched by the keyword rules in `taxonomy.json`, as on the globe.

| Question | Rule |
|---|---|
| Is it growing? | Trial starts worldwide, each trial counted once, in the last three years against the first three, tested for chance as under Trends |
| Where is it tested? | The three countries with a site in the largest share of recent trials, with their earlier share. Each period needs 20 trials |
| Where is it made? | Countries with a drug substance record, a drug product record and both, then those with an Official commercial drug substance record |
| Who makes it? | Companies named as makers, and how many are named in more than one country |
| Who supplies it? | Where a customs code holds the modality: the commonest largest supplier, counting countries that import at least $1 million, and how many rely on one supplier for half or more |

Trade never appears as a map, a value across countries or a ranking. Besides the sentences, the page groups each importing country under its largest supplier, A to Z, which Sa'ad allowed on this page only (1 January 2027). The side-by-side table keeps the menu's order.

A country's short conclusion also names the modality whose trials rose most there, beside the worldwide rise. It needs 10 trials in the first three years, 20 in the last three and a change larger than chance.

## Maps that combine or animate

- **Provisional bands** are striped on the Overview map, so the doubt shows without reading the legend. Borderline bands have no stripes; the pointer, table and sidebar say so in words, and "About this map" counts both kinds for each band. The key itself gives only the band and its number of countries. Dots, not stripes, now mark "searched, nothing found".
- **Trials started, year by year** uses the same four steps every year (1, 10, 100 and 1,000), so colours can be compared as the slider moves.
- **Tested against made** sets at least 10 open trials (`standout_trials`) beside any manufacturing record, for one modality. The two stay separate facts: trials feed no grade. "No evidence held" covers both "Not assessed" and "No public evidence", so the pointer, sidebar and table always say which.

## What Compare shows first

Compare opens with one line for what the chosen countries share: band, regulator, income group and how many modalities are on record in all of them or none. Below it are the trial measures with each country marked, then the facts and modalities that differ. A modality differs when some of the countries have a drug substance or drug product record and others do not. Nothing says which country is ahead. The full tables stay below.

## Flat maps

The Modalities page opens with one small flat map per modality, coloured by the best manufacturing grade held for drug substance or drug product. Each modality, medicine and company page opens with the same map. A tiny country becomes a dot so it can be seen. Every map has a key in words, and the counts and tables on the same page say what it shows.

## Charts about one country

- **From trial to product**, on Compare, puts open trials beside the best grade for drug substance and drug product, one row per modality. "Not assessed", "Searched, none found" and "Does not apply" stay different words. A profile shows the same grades in its grid of sixteen modalities.
- **Beside other countries** marks every country with at least 20 open trials on five measures (`insight.spread`), with the chosen one in red. Sa'ad allowed it on profiles (1 January 2027) and at the top of Compare (2 January 2027): state no position and never combine the measures.

## Charts

The Charts page answers three questions by fixed rules, and none orders countries.

- **Tested here, made where?** For each modality with tagged trials, the number of countries with at least 10 open trials (`standout_trials`) and the number with any record of drug substance or drug product. The counts have different thresholds and stay separate facts: trials feed no grade.
- **What if one country stopped making?** One square for each EU-authorised biologic whose EMA document names its active substance makers (`medicines.places`, published as `index/products.json`). A product counts as having no maker left when every maker named is in the chosen country. It says nothing about stock, volume or likelihood, so never word it as a risk score.
- **Ten years of trials.** Trial starts by year from `trends.json`. The two countries with the most starts in the latest year are always drawn, the reader picks a third, and the small charts show every country with at least 500 starts in the first three years, A to Z, each on its own scale.

**Save as a picture** draws the chart on show, or the flat map on a modality, medicine or company page, as a PNG. The title, key, main caveat, source, date and credit are part of the picture, so it stays honest when it is shared without the page.

## Opening view

A first visit shows five findings, one per theme. `insight.highlights` and `modalities.findings` pick each by a fixed rule and print the rule beside it, with its source and date.

| Theme | Rule |
|---|---|
| Research trend | The largest rise and the largest fall in trial starts, among countries with at least 500 starts in the first three years (`highlight_starts`) |
| Testing and making | The modality with the widest gap between the number of countries testing it and the number with a record of making it, as on the Charts page |
| Modalities | The largest clear rise in trial starts worldwide, among modalities with at least 100 starts in the first three years (`highlight_modality_starts`), and the country with a site in most of the recent ones |
| Supply | The product group where one country is most often the largest supplier, among groups that at least 100 countries import (`highlight_importers`) |
| Regulators | How many countries have a regulator on a WHO list |

They describe change, gaps and coverage. None orders countries by capability. "Show on the globe" turns the map to what a finding describes (`turn`) and leaves the findings open.

The manufacturing and treatment maps open on the entry where the most countries have records of their own, unless the reader has already chosen a modality or area.

## Table

The table has the country card's seven headings and shows each headline in a few words, with the full headline on pointing. Coloured cells always carry their words or number. For treatment, "approved", "available" and "deliverable" stay three answers, and one that nobody has collected is left out. Manufacturing shades at 1 to 5, 6 to 10 and 11 or more modalities. The manufacturing grid is the table's second tab. On Overview the band is the first column. The chosen map joins as a first column unless a heading already shows it. Filters combine: a country must meet every one chosen, and filtering by a modality adds its evidence as a column. A missing country may only lack evidence here, and the table says so. Sorting uses the number in the headline. "Research focus" has no number, so it sorts by name.

## Methods page

The site's methods page repeats these rules in plain words and takes its numbers from `taxonomy.json`. When a method change moves figures without new evidence, add a line at the top of `data/curated/changes.csv`; the page lists it under "What changed".
