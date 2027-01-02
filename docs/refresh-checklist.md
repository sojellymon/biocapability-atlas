The monthly refresh publishes itself. A source that fails, or whose countries or trials fall by more than 20%, keeps its previous snapshot, and GitHub emails you about the failed run. Nothing here is needed for the site to keep working. The search for new records and sources is separate: see `docs/search-run.md`.

**Worth doing each quarter (January, April, July and October)**
- [ ] Reopen both WHO lists; update `regulatory.csv` and its `data_as_of`.
- [ ] In April 2027: WHO's transitional list ends on 31 March 2027 and the build drops it. If WHO extends it, update `transitional.csv` and `TRANSITIONAL_UNTIL` in `pipelines/build.py`; if not, delete the file.
- [ ] Download the "annual registration status" file from the FDA DECRS page in a browser, then run `python pipelines/decrs.py path/to/drls_reg.txt YYYY-MM-DD` with the file's date. Commit only `data/refreshed/decrs.json`: the FDA file holds contact details. Registrations not renewed by 31 December drop out, so expect a lower count each January.
- [ ] With the same FDA file, run `python pipelines/us_labels.py path/to/drls_reg.txt YYYY-MM-DD path/to/labels.jsonl`. Keep `labels.jsonl` outside the repository: with it, only new or revised labels are opened; without it, the run takes about an hour. Commit only `data/refreshed/us_labels.json`. Look for new company names that need joining in `company_names.csv`.
- [ ] Run `python pipelines/ema_sites.py` (needs `pdftotext`). It downloads only the EMA documents revised since the last run. Read the medicines it lists as having no document, an address without a country, or a country without a named maker.
- [ ] UK approvals: run `python pipelines/uk_approvals.py` (needs `pdftotext`, about three minutes) and commit `data/refreshed/approvals/GBR.json`.
- [ ] Japan approvals: save the list of approved products since April 2004 (PDF) from [PMDA](https://www.pmda.go.jp/english/review-services/reviews/approved-information/drugs/0002.html) in a browser, run `python pipelines/japan_approvals.py path/to/file.pdf` (needs `pdftotext`) and commit `data/refreshed/approvals/JPN.json`. Never download it with a script: PMDA does not allow it.
- [ ] South Korea approvals: download the CSV from [the medicine standard code page](https://www.data.go.kr/data/15067462/fileData.do) in a browser (the button reads 다운로드; no account needed), keep the date at the end of its name, run `python pipelines/korea_approvals.py path/to/file.csv` and commit `data/refreshed/approvals/KOR.json`.
- [ ] Each January, South Korea trial approvals: on the [ministry's trial search](https://nedrug.mfds.go.kr/searchClinic), set the approval dates to the last three full years (the most it allows), press 검색 and then 엑셀 다운로드, run `python pipelines/korea_trials.py path/to/file.xlsx` and commit only `data/refreshed/korea_trials.json`. Never use a script to download it: the site bars them.
- [ ] Trade data (BACI) comes out each January, and the monthly job picks it up. Read CEPII's release notes: past years can change between releases.
- [ ] Look for newer licence lists from Ghana and Rwanda, and replace their rows in `licensed_makers.csv`.
- [ ] Reopen the company reports in `capacity.csv` and replace any figure that has a newer report.
- [ ] Reopen the three pages in `recognition.csv` (EMA's agreements, the Commission's active-substance list, MHRA's guidance), and update rows and `data_as_of`.
- [ ] OECD jobs: the table is named by year (`DF_STAN_2025`). When the OECD publishes the next one, change `PEOPLE` in `pipelines/industry.py`.
- [ ] Recheck the links in `evidence.csv` and look for newer records.
- [ ] Any "Unplaced country names" in the job log? Add them to `ALIASES` in `pipelines/common.py`.
