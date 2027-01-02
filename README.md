# BioCapability Atlas

An interactive globe of public evidence on each country's pharma and biotech capability: regulator standing, manufacturing by modality, treatment by therapeutic area, and clinical trials. Non-commercial, country level, refreshed monthly.

## Put it on GitHub

1. Create an empty **public** repository, for example `biocapability-atlas`. No README, no licence.
2. In this folder:
   ```
   git init -b main
   git add .
   git commit -m "Initial build"
   git remote add origin https://github.com/YOUR-USERNAME/biocapability-atlas.git
   git push -u origin main
   ```
3. **Settings > Pages > Source**: choose **GitHub Actions**.
4. **Actions > Deploy site > Run workflow**. The site appears at `https://YOUR-USERNAME.github.io/biocapability-atlas/`.
5. **Actions > Monthly data refresh > Run workflow**. It updates the trial and coverage layers and redeploys the site. After that it runs itself on the 3rd of each month.

GitHub pauses scheduled jobs in public repositories after 60 days without activity. The monthly refresh commit counts as activity.

## Set up the Claude Project

- **Name:** BioCapability Atlas
- **Description:** Builds and maintains a non-commercial globe of public evidence on national pharma and biotech capability. Country level, monthly refresh, every claim sourced and dated.
- **Instructions:** paste `docs/project-instructions.md`.
- **Knowledge:** add this repository from GitHub and select `docs/`, `data/curated/` and `pipelines/`. Press sync after each merge.

Start with the first prompt in `docs/roadmap.md`. To have Claude edit the repository directly, open it in Claude Code, which reads `CLAUDE.md`.

## Run it locally

Needs Python 3.11 or later and Node 22 or later.

```
python pipelines/ctgov.py       # optional: live trial counts
python pipelines/who_uhc.py     # optional: WHO coverage index
python pipelines/fda_labels.py  # optional: country of manufacture on US labels, about 6 minutes
python pipelines/ema_sites.py   # by hand, quarterly: where EU-authorised biologics are made
python pipelines/who_ncd.py     # optional: WHO survey of treatment availability
python pipelines/who_stats.py   # optional: WHO's yearly treatment figures
python pipelines/eurostat.py    # optional: operations done, Europe
python pipelines/oecd.py        # optional: medicines used and operations done, OECD members and partners
python pipelines/ema.py         # optional: EMA approvals
python pipelines/fda_approvals.py  # optional: US approvals, about 2 minutes
python pipelines/fda_biologics.py  # optional: US vaccines, cell and gene therapies; 12 minutes the first time
python pipelines/openalex.py    # optional: research articles
python pipelines/published_trials.py  # optional: published trials from other registers
python pipelines/umin.py       # optional: Japan's UMIN trial register
python pipelines/who_pq.py      # optional: WHO prequalification; slow the first time
python pipelines/trade.py       # optional: imports and exports; 300 MB when there is a new release
python pipelines/build.py
cd web && npm install && npm run dev
```

## Add evidence

Put each batch of rows in a new file of its own, such as `data/curated/evidence/2026-12-europe.csv`, with the same header as `data/curated/evidence.csv`. New sources and empty searches work the same way, in `sources/` and `searched/`. So does a line for "What changed" on the methods page: give each pull request its own file, such as `changes/2026-12-31-download.csv`. The build reads the main file and every batch file together. Do not add rows to the end of the main files: two pull requests that do so conflict. To correct a row, edit it where it is.

Valid items and axes are in `taxonomy.json`. The tier comes from the record's class, age and agreement with other sources. `reviewed_on` is optional: date it if you have opened the record yourself. `docs/scoring.md` has the rules.

## Layout

| Path | Contents |
|---|---|
| `data/curated/` | Hand-kept tables: regulators, evidence, searches, sources, taxonomy |
| `data/refreshed/` | Monthly snapshots written by the refresh job |
| `pipelines/` | Source connectors and scoring |
| `web/` | The site |
| `web/public/data/` | Built, not committed: `atlas.json` (a summary of every country, loaded at the start), `country/XXX.json` (everything on one country, loaded when opened) and `index/` (shared look-ups, loaded on demand), and `download/` (the spreadsheets readers can take away, from `pipelines/download.py`). New data set on a country in `build.py` goes to its own file; add it to `summary()` only if the globe, table or search needs it |
| `docs/` | Instructions, scoring, sources, roadmap |

Boundaries come from Natural Earth. The atlas's own data (grades, bands, summaries and selection) is under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Facts and figures from the sources stay under each source's own terms. No licence is set for the code, so others have no right to reuse it until you add one.
