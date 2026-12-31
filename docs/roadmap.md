# Roadmap

Work through these prompts in order, one per pull request.

**Phase 1: prove the method on seven countries**
UK, Ireland, South Korea, India, Saudi Arabia, Egypt, with the US as the reference.

1. "Read the docs folder and `sources.csv`. For each source marked `next`, find its reuse terms, quote the deciding phrase with a link, and recommend live or blocked. Change nothing yet."
2. "Using MHRA-GMDP, find official evidence for UK mAbs, viral vectors, autologous cell therapy and sterile fill-finish. Add rows to `evidence.csv` with `reviewed_on` blank, and log empty searches."
3. "Do the same for Ireland and for South Korean, Indian, Saudi and Egyptian sites holding certificates in EudraGMDP. Look records up individually."
4. "Add haematological cancer delivery evidence for the seven countries from FACT, JACIE and national lists."
5. "Add the FDA CGT product list and the EMA ATMP list as approved-axis evidence for the US, and for the EU member states in scope."
6. "Add a DECRS connector that counts registered manufacturing sites by country. Show it in the panel as US-registered sites, with no modality."
7. "Take 100 random trials and compare the keyword tags in `taxonomy.json` with your own reading. Report precision and recall by modality and area, then propose fixes."

**Gate.** Continue only if at least 60% of the cells you assessed for these seven countries land above "No public evidence", and two people who know the field agree with the Confirmed cells.

**Phase 2: 30 countries**

8. "Design an ICTRP import from a manual portal export. Keep its counts separate from ClinicalTrials.gov."
9. "Add a globe layer: highest tier for a modality and stage the user picks."
10. "Audit the site against `docs/project-instructions.md` and WCAG 2.2 AA. List defects before fixing any."
