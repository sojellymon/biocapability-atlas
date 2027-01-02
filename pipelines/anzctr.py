"""Australian New Zealand Clinical Trials Registry: medicine trials in the two countries, by the year they started, that ClinicalTrials.gov misses.

ANZCTR lets anyone download every trial as a spreadsheet, and allows reuse with credit, the processing date and a note of any
changes, if the copy is kept current. It bars software it has not approved, so a person saves the file each quarter: search for
nothing at PAGE, then choose "Download all ANZCTR trials in Excel".

A trial counts when it is interventional, was not withdrawn and the sponsor's intervention code is "Treatment: Drugs". A prevention
trial with a phase also counts if its title says vaccine, because vaccines have no code of their own. Trials that a number or title
links to ClinicalTrials.gov are left out, as for Japan (see umin.py). The count enters no band, rate or trend.

Only counts are kept. The file holds people's names and contact details, so never commit it.

    python pipelines/anzctr.py path/to/TrialDetails.xlsx YYYY-MM-DD    (the date of the download)
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator
from datetime import date, timedelta

import umin
from common import country_lookup, get_json, now, save_refreshed, taxonomy
from ctgov import BASE
from ctis import Known, other_register
from sheets import workbook
from trends import window

PAGE = "https://www.anzctr.org.au/TrialSearch.aspx"
DRUGS, PREVENTION = "Treatment: Drugs", "Prevention"
VACCINE = re.compile(r"vaccin|immuni[sz]", re.I)
NUMBER = re.compile(r"126\d{11}")


def day(serial: str) -> str:
    """Excel counts days from the end of 1899."""
    return (date(1899, 12, 30) + timedelta(float(serial))).isoformat() if serial else ""


def records(rows: Callable[[str | None], Iterator[dict]]) -> Iterator[dict]:
    """One record a trial, in the shape umin.py uses."""
    def group(sheet: str, column: str) -> dict[str, list[str]]:
        out = defaultdict(list)
        for r in rows(sheet):
            out[r["TRIAL ID"]].append(r[column])
        return out

    codes, abroad = group("INTERVENTION CODE", "INTERVENTION CODE"), group("COUNTRY OUTSIDE AUSTRALIA", "COUNTRY")
    numbers, conditions = group("ADDITIONAL TRIAL IDENTIFIERS", "ADDITIONAL TRIAL IDENTIFIERS"), group("HEALTH CONDITION", "HEALTH CONDITION")
    for t in rows("TRIAL"):
        i = t["TRIAL ID"]
        places = {"AUS"} if "Australia" in t["RECRUITMENT COUNTRY"].split(",") else set()
        yield {"id": t["ACTRN"], "title": t["STUDY TITLE"], "formal": t["SCIENTIFIC TITLE"], "a": " ".join(numbers[i]), "b": t["RELATED TRIAL RECORDS"], "note": "",
               "start": day(t["ACTUAL START DATE"] or t["ANTICIPATED START DATE"]), "condition": " | ".join(conditions[i]), "tested": t["INTERVENTIONS"],
               "study": t["STUDY TYPE"], "status": t["RECRUITMENT STATUS"], "phase": t["PHASE"], "codes": set(codes[i]), "places": places | ({"NZL"} if "New Zealand" in abroad[i] else set())}


def medicine_trial(r: dict) -> bool:
    vaccine = PREVENTION in r["codes"] and r["phase"].startswith("Phase") and VACCINE.search(f"{r['title']} {r['formal']}")
    return r["study"] == "Interventional" and r["status"] != "Withdrawn" and bool(r["places"]) and (DRUGS in r["codes"] or bool(vaccine))


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"Save every trial from {PAGE} in a browser, then pass the file's path and the date of the download.")
    saved = date.fromisoformat(sys.argv[2]).isoformat()
    years = window(get_json(f"{BASE}/version")["dataTimestamp"][:10])
    every = list(records(workbook(sys.argv[1])))
    mine = [r for r in every if medicine_trial(r) and r["start"][:4].isdigit() and int(r["start"][:4]) in years]
    there = list(other_register({"filter.advanced": "AREA[StudyType]INTERVENTIONAL AND (AREA[LocationCountry]Australia OR AREA[LocationCountry]New Zealand OR AREA[SecondaryId]ACTRN)"}))
    cited = set(NUMBER.findall(str([s["protocolSection"]["identificationModule"].get("secondaryIdInfos") for s in there])))
    left = umin.missed(mine, Known(there, country_lookup()), cited)
    print(f"anzctr: {len(every)} studies, {len(mine)} medicine trials in the two countries started {years[0]} to {years[-1]}, {len(left)} not found on ClinicalTrials.gov")
    save_refreshed("anzctr.json", {"source_id": "anzctr", "page": PAGE, "data_as_of": saved, "retrieved_at": now(), "years": years,
                                   "countries": {c: umin.tally([r for r in left if c in r["places"]], years, taxonomy()) for c in ("AUS", "NZL")}},
                   size=lambda cs: sum(c["total"] for c in cs.values()))


if __name__ == "__main__":
    main()
