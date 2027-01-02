"""UMIN Clinical Trials Registry (Japan): medicine trials with a site in Japan, by the year they started, that ClinicalTrials.gov misses.

UMIN publishes its whole register as one file a day, free for non-commercial use with credit and the processing date.
Sa'ad chose on 2 January 2027 to use that file, knowing that the host's robots file bars Claude's own crawlers. Read the file only, never the pages.

A trial counts when its sponsor calls it interventional, gives medicine or vaccine as the type of intervention and includes Japan, and when no
link to ClinicalTrials.gov turns up: neither record gives the other's number, and no title there is the same or close.
Starts are counted, not open trials, because many records have said "open" since 2010 without an update.
Only Japan has this register here, so the count enters no band, rate or trend. Since 2018 many Japanese trials must go on another register, jRCT,
which asks for permission before its data is used in bulk. So a fall here is partly a move, not less research.

    python pipelines/umin.py
"""
from __future__ import annotations

import csv
import io
import re
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator

from common import country_lookup, fetch, get_json, matcher, now, save_refreshed, taxonomy
from ctgov import BASE
from ctis import Known, other_register
from trends import window

URL = "https://upload.umin.ac.jp/ctr_csv/ctr_data_e.csv.zip"
FIELDS = {"id": "Unique ID issued by UMIN", "title": "Public title", "formal": "Scientific Title", "region": "Region", "condition": "Condition", "study": "Study type",
          "kind": "Type of intervention", "start": "Anticipated trial start date", "a": "Study ID_1", "b": "Study ID_2", "note": "Other related information"}
TESTED = "Interventions/Control_"
MEDICINE = {"Medicine", "Vaccine"}
NCT = re.compile(r"NCT0(?!0{7})\d{7}")


def records(text: Iterable[str]) -> Iterator[dict]:
    """The file has a row of section names above the row of column names, and some column names repeat."""
    csv.field_size_limit(10**9)
    table = csv.reader(text)
    next(table)
    head = next(table)
    if missing := [f for f in FIELDS.values() if f not in head]:
        raise SystemExit(f"umin: columns missing: {missing}; keeping the previous snapshot")
    at = {k: head.index(f) for k, f in FIELDS.items()}
    arms = [i for i, h in enumerate(head) if h.startswith(TESTED)]
    for row in table:
        if len(row) == len(head):
            yield {k: row[i].strip() for k, i in at.items()} | {"tested": " | ".join(row[i] for i in arms if row[i])}


def medicine_trial_in_japan(r: dict) -> bool:
    return r["study"] == "Interventional" and "Japan" in r["region"].split(":") and bool(MEDICINE & set(re.split(r"[:,]", r["kind"])))


def missed(trials: Iterable[dict], known: Known, cited: set[str]) -> list[dict]:
    """Those that no number or title links to ClinicalTrials.gov."""
    return [r for r in trials if r["id"] not in cited and not NCT.search(f"{r['a']} {r['b']} {r['note']}")
            and not any(t and (known.linked("", t) or known.similar(t, r["start"])) for t in (r["title"], r["formal"]))]


def tally(trials: Iterable[dict], years: list[int], tax: dict) -> dict:
    modalities, areas = matcher(tax["modalities"]), matcher(tax["areas"])
    started, modality, area = Counter(), Counter(), Counter()
    for r in trials:
        started[int(r["start"][:4])] += 1
        modality.update(k for k, rx in modalities.items() if rx.search(f"{r['title']} | {r['tested']}"))
        area.update(k for k, rx in areas.items() if rx.search(r["condition"]))
    return {"total": sum(started.values()), "started": [started[y] for y in years], "area": area, "modality": modality}


def main() -> None:
    years = window(get_json(f"{BASE}/version")["dataTimestamp"][:10])
    with zipfile.ZipFile(io.BytesIO(fetch(URL, "application/zip"))) as z, z.open(z.namelist()[0]) as f:
        every = list(records(io.TextIOWrapper(f, "utf-8-sig", errors="replace", newline="")))
    mine = [r for r in every if medicine_trial_in_japan(r) and r["start"][:4].isdigit() and int(r["start"][:4]) in years]
    there = list(other_register({"filter.advanced": "AREA[StudyType]INTERVENTIONAL AND (AREA[LocationCountry]Japan OR AREA[SecondaryId]UMIN)"}))
    cited = set(re.findall(r"UMIN0\d{8}", str([s["protocolSection"]["identificationModule"].get("secondaryIdInfos") for s in there])))
    left = missed(mine, Known(there, country_lookup()), cited)
    print(f"umin: {len(every)} studies, {len(mine)} medicine trials in Japan started {years[0]} to {years[-1]}, {len(left)} not found on ClinicalTrials.gov")
    save_refreshed("umin.json", {"source_id": "umin", "data_as_of": now()[:10], "retrieved_at": now(), "years": years, "countries": {"JPN": tally(left, years, taxonomy())}},
                   size=lambda cs: sum(c["total"] for c in cs.values()))


if __name__ == "__main__":
    main()
