# The weekly search run

Two jobs keep the atlas current. The **monthly refresh** (GitHub Actions) rereads every automated source. The **weekly search run** (Claude, every Monday) looks for records and sources the atlas does not have yet. This page is the guide for the second.

## What one run covers

`pipelines/next_searches.py` picks the targets. The run does not choose its own.

| Part | Most a run | Picked by |
|---|---|---|
| Ranked gaps | 10 entries | `data/curated/search_priorities.csv`, lowest rank first. Places it does not use go to manufacturing |
| Blank manufacturing entries | 6 | Likeliest to have something to find, spread across regions |
| Blank treatment entries | 4 | The same |
| Ageing entries | 4 | Every record has lapsed or will within two months |
| Possible source | 1 | The open lead in `data/curated/source_leads.csv` checked longest ago |
| New leads | one look | See "Finding new sources" |

Countries in `data/curated/search_elsewhere.csv` are being searched in other work, so only their ranked gaps are picked until the date given. If a run meets a strong record for one by chance, add it, with its own line in the log that says so.

No country gets more than three entries a run. An entry that was searched rests for 180 days.

## Steps

1. Start a branch from the newest `main`. Read `docs/scoring.md`, `docs/sources.md` and this page.
2. Run `python pipelines/build.py`, then `python pipelines/next_searches.py YYYY-MM-DD --write` with today's date. This writes the log, `data/curated/search_runs/YYYY-MM-DD.csv`, with every outcome blank. Skip a target that an open pull request already covers: mark it `unclear` and name the pull request.
3. Search for each entry, in English and in the country's main language. Look in this order: the regulator's own lists, accreditors and health services, papers, company filings, national news.
4. Before adding a record, open it. Find the sentence that names the activity and places it in the country. Then read the finished row against that sentence once more. If you cannot open the record, do not add it.
5. Put results in files of their own, named `YYYY-MM-DD-search.csv`, in `evidence/`, `searched/`, `sources/` and `changes/`.
6. Give every line of the log an outcome.
7. Run `python pipelines/bands.py YYYY-MM-DD-search`, the tests and the build. Commit, then run `python pipelines/check_run.py YYYY-MM-DD`.
8. Open one pull request. For each record, quote the sentence it rests on. List new sources with the phrase that allows their use. List separately every source that states no reuse terms, as `check_run.py` prints them, and repeat that list in the weekly report.

## Outcomes

| Outcome | Means | Also needs |
|---|---|---|
| `added` | A record was found and added | A row in `evidence/` |
| `nothing` | A proper search found nothing | A row in `searched/`, which shows as "No public evidence" |
| `rejected` | Something was found but does not meet the rules | The reason |
| `unclear` | The search could not be finished, or what it found does not settle the question | The reason. The entry stays as it was |
| `adopt` | For a possible source: its terms are clear and it is worth a connector | What it would fill |
| `retry`, `needs owner` | For a possible source: it did not load, or its terms are unclear | The reason |

Use `nothing` only after a real search. If sites failed to load, it is `unclear`. Update the lead's `status` and `last_checked` in `source_leads.csv` to match.

## Pages that state no reuse terms

On 1 January 2027 the owner agreed that a run may use these without asking, within limits:

- single facts, in our own words, with a link. Never a whole register or dataset, and no more than 5 records a run from one source
- look for the terms first: the footer, the terms or legal page, and the document itself
- the `terms_note` must read exactly `No reuse terms found. Single facts in our own words with a link`, or start `Copyright notice only; no reuse terms found.` if the page carries only a copyright line. That wording also keeps the source out of the download
- "All rights reserved", a ban on copying, a need for permission, or terms you cannot interpret are different. Say so in the note, and the run goes to the owner

## Finding new sources

Each run looks for sources not on the list, one theme at a time, in this order: medicines regulators' licence and GMP lists; national open-data portals; accreditors and professional registries; UN, development bank and regional bodies; industry associations; trial registries. Add what looks useful to `source_leads.csv` as `untested`. Never adopt a source in the run that finds it: it waits for its own check.

A new automated source gets its own connector, tests and pull request, never a place in the search pull request.

## What controls it

`pipelines/check_run.py` stops a run that:

- changes anything except its own new files, the lead list and the band log. So it cannot alter scoring, code or an existing record
- leaves a target without an outcome, adds a record the log does not mention, or adds a source no record uses
- adds an undated record, a link to a home page, or a record already on the atlas
- adds more than 30 records or 5 sources
- fills in `reviewed_on` or `terms_checked`

It sends the run to the owner when a new source's terms are unclear or restrict reuse, when more than 5 records come from one source that states no terms, when more than three countries change band, or when one moves by more than one band. Otherwise it may be merged once GitHub's tests pass.

The script cannot tell whether a record says what its row claims. Step 4 is the only control on that.

If a search run goes wrong after merging, revert its one pull request.
