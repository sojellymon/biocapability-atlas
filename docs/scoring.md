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

The record must name the activity and place it in the country. A GMP certificate that does not state the modality is not official evidence for that modality.

## Tiers

| Tier | Label | Rule |
|---|---|---|
| T1 | Confirmed | At least one official record, dated, in shelf life and checked by a person |
| T2 | Likely | A checked official record past its shelf life, or two checked, in-date records from different sources |
| T3 | Signal | Any other evidence, including anything unchecked or undated |
| T0 | No public evidence | Logged in `searched.csv`, nothing found |
| NA | Not assessed | Nobody has looked |

Confidence is high for a T1 record up to 12 months old, medium for an older T1 and for T2, and low for T3.

Tiers are recalculated at each build, so evidence ages without anyone editing it.
