# Scoring

One cell is one country, one item and one axis.

- Manufacturing: 16 modalities by clinical DS, commercial DS, clinical DP, commercial DP.
- Treatment: 14 therapeutic areas by approved, available, deliverable.

## Evidence classes

| Class | What counts | Shelf life |
|---|---|---|
| `official` | Regulator licence or GMP certificate, accreditor listing, or the health service's own designation | 36 months |
| `proxy` | Industry survey, company filing, trade figure, peer-reviewed paper | 24 months |
| `announcement` | Press release, planned or unlicensed facility | 12 months |

The record must name the activity and place it in the country. A GMP certificate that does not state the modality is not official evidence for that modality. Where the modality or axis is inferred, class the row as `proxy`. One convention on stage: a manufacturing licence or GMP report counts as commercial unless it says the activity is for investigational products.

Nobody has to review a record. `reviewed_on` is an optional note that the owner has opened it. The panel shows it, and it does not change a tier.

## Tiers

| Tier | Label | Rule |
|---|---|---|
| T1 | Official record | At least one official record, dated and in shelf life |
| T2 | Likely | An official record past its shelf life, or two in-date records from different sources |
| T3 | Signal | Any other evidence: a single proxy or announcement, or undated or lapsed records |
| T0 | No public evidence | Logged in `searched.csv`, nothing found |
| NA | Not assessed | Nobody has looked |

Confidence is high for a T1 record up to 12 months old, medium for an older T1 and for T2, and low for T3.

Tiers are recalculated at each build, so evidence ages without anyone editing it. The panel marks records past their shelf life.

Some official records are written by a connector, not by hand. EMA's list of centrally authorised medicines fills the approved axis for the 30 EU and EEA countries, with areas grouped by keyword from the disease terms EMA itself assigns. They stay `official` because the record names the disease. They are marked EU-wide and left out of the table's entry counts, because one shared authorisation says nothing particular to a country. The summary states how many are generics or biosimilars. WHO's prequalification lists fill manufacturing cells: medicines and APIs as `official`, because the pages state the manufacturing sites, and vaccines as `proxy`, because they state only the maker's country or, failing that, its regulator's. WHO's NCD Country Capacity Survey fills treatment cells as `proxy`, because governments report on themselves and the area is inferred from the medicine or service asked about. Medicines count as available and services as deliverable. The survey gives only a year, so records are dated 31 December of that year. A "No" is quoted beside a "Yes" in the same cell and never creates a cell on its own, so such a cell still reads "Not assessed".

## Research activity

Each modality and therapeutic area also has a band for open drug and biologic trials with a site in the country: Low (1 to 9), Medium (10 to 99) or High (100 or more). The bands are fixed so that a country's band does not move because another country changed. They are set in `activity_bands` in `taxonomy.json`.

A trial counts if ClinicalTrials.gov lists at least one drug, biological, genetic or combination-product intervention. Other interventional trials (devices, surgery, behaviour, radiation alone, supplements) are totalled separately in the panel and feed no band.

This is the low-resolution layer. It covers most countries, updates itself, and shows clinical research only. It never feeds a tier or creates an evidence cell. Tags are keyword matches whose accuracy has not been measured yet (roadmap step 7). "Not tracked" means no keyword rule exists for that item. "None listed" means no matching trial.
