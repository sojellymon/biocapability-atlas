The monthly refresh publishes itself. A source that fails, or whose countries or trials fall by more than 20%, keeps its previous snapshot, and GitHub emails you about the failed run. Nothing here is needed for the site to keep working.

**Worth doing each quarter (January, April, July and October)**
- [ ] Reopen both WHO lists; update `regulatory.csv` and its `data_as_of`.
- [ ] Download the "annual registration status" file from the FDA DECRS page in a browser, then run `python pipelines/decrs.py path/to/drls_reg.txt YYYY-MM-DD` with the file's date. Commit only `data/refreshed/decrs.json`: the FDA file holds contact details. Registrations not renewed by 31 December drop out, so expect a lower count each January.
- [ ] Recheck the links in `evidence.csv` and look for newer records.
- [ ] Any "Unplaced country names" in the job log? Add them to `ALIASES` in `pipelines/common.py`.
