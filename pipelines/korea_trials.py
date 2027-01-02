"""South Korea: medicine trials its regulator approved each year, by phase and by where the medicine was developed.

The Ministry of Food and Drug Safety (MFDS) lets anyone save its trial list as a spreadsheet, and the national data portal
puts no limits on reuse. Titles are in Korean and no row gives a ClinicalTrials.gov number, so this is the regulator's own
total beside ours, never an addition to it. Bioequivalence studies, which test a copy against the original, are counted apart.

Only counts are kept. The file names sponsors and hospitals, so never commit it.

Run by hand each January. The ministry's site bars automated reading, so a person saves the files from PAGE in a browser,
at most three years of approval dates in each:
    python pipelines/korea_trials.py path/to/file.xlsx [more.xlsx ...]
A year counts once the files hold approvals from both its January and its December. Years not in the files keep their counts.
"""
from __future__ import annotations

import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from xml.etree import ElementTree

from common import REFRESHED, now, save_refreshed

PAGE = "https://nedrug.mfds.go.kr/searchClinic"
NAME = "korea_trials.json"
PHASE, DEVELOPED, APPROVED = "임상시험 단계", "개발지역", "승인일"
BIOEQUIVALENCE, INVESTIGATOR, EXTENSION, HERE = "생동", "연구자 임상시험", "연장", "국내개발"
XML = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def rows(path: str) -> Iterator[dict]:
    """Rows of the first sheet, by column name."""
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            shared = ["".join(t.text or "" for t in s.iter(f"{XML}t")) for s in ElementTree.fromstring(z.read("xl/sharedStrings.xml"))]
        sheet = ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml"))
    head = None
    for row in sheet.iter(f"{XML}row"):
        cells = {}
        for i, c in enumerate(row.iter(f"{XML}c")):
            text = "".join(t.text or "" for t in c.iter(f"{XML}t")) or c.findtext(f"{XML}v") or ""
            cells[re.sub(r"\d", "", c.get("r", "")) or i] = (shared[int(text)] if c.get("t") == "s" and text else text).strip()
        if head is None:
            head = cells
            if missing := {PHASE, DEVELOPED, APPROVED} - set(head.values()):
                raise SystemExit(f"{path}: columns missing: {sorted(missing)}")
        else:
            yield {name: cells.get(k, "") for k, name in head.items()}


def phase(text: str) -> str:
    """'2b상' is phase 2 and '1/2a상' is phase 1/2. An investigator's own trial has no phase in the list."""
    if text in (INVESTIGATOR, EXTENSION):
        return "investigator" if text == INVESTIGATOR else "extension"
    return "/".join(sorted(set(re.findall(r"[0-4]", text)))) or "other"


def tally(trials: Iterable[dict]) -> dict[str, dict]:
    by_year, months = defaultdict(list), defaultdict(set)
    for r in {tuple(sorted(r.items())): r for r in trials}.values():  # the same row can be in two files
        if not re.fullmatch(r"20\d\d-\d\d-\d\d", r[APPROVED]):
            raise SystemExit(f"unexpected approval date: {r[APPROVED]!r}")
        by_year[r[APPROVED][:4]].append(r)
        months[r[APPROVED][:4]].add(r[APPROVED][5:7])
    out = {}
    for year, found in by_year.items():
        if not {"01", "12"} <= months[year]:
            print(f"{year}: not a full year, left out")
            continue
        new = [r for r in found if r[PHASE] != BIOEQUIVALENCE]
        out[year] = {"trials": len(new), "bioequivalence": len(found) - len(new), "home": sum(r[DEVELOPED] == HERE for r in new), "phase": Counter(phase(r[PHASE]) for r in new)}
    return out


def main(paths: list[str]) -> None:
    if not paths:
        raise SystemExit(f"Save the spreadsheets from {PAGE} in a browser, then pass their paths.")
    found = tally(r for p in paths for r in rows(p))
    path = REFRESHED / NAME
    before = json.loads(path.read_text(encoding="utf-8"))["countries"]["KOR"]["years"] if path.exists() else {}
    years = before | found
    span = sorted(map(int, years))
    if not span or span != list(range(span[0], span[-1] + 1)):
        raise SystemExit(f"years missing between files: {span}")
    save_refreshed(NAME, {"source_id": "mfds_trials", "page": PAGE, "data_as_of": now()[:10], "retrieved_at": now(), "countries": {"KOR": {"years": years}}},
                   size=lambda cs: sum(y["trials"] for c in cs.values() for y in c["years"].values()))
    for y in span:
        print(y, years[str(y)])


if __name__ == "__main__":
    main(sys.argv[1:])
