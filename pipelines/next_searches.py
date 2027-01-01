"""Pick what the weekly search run looks for, and start its log.

    python pipelines/build.py                            # first, so the gaps are today's
    python pipelines/next_searches.py 2027-01-04         # print the picks
    python pipelines/next_searches.py 2027-01-04 --write # and write data/curated/search_runs/2027-01-04.csv

The picks are entries to search by hand and one possible new source to test. Ranked gaps in
search_priorities.csv come first. The rest follow fixed rules, so a run never chooses its own
targets. Countries in search_elsewhere.csv are being searched in other work, so the fixed rules
skip them until the date given. The guide is docs/search-run.md.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta

from common import CURATED, ROOT, rows, taxonomy

PICKS = {"priority": 10, "manufacturing": 6, "treatment": 4, "ageing": 4}  # entries a run, by reason
PER_COUNTRY = 3
WAIT = 180  # days before an entry already searched is searched again
SOON = 60  # days before its records lapse that an entry is searched for newer ones
SMALL = 1_000_000  # places with fewer people wait until someone ranks them
LEADS_OPEN = ("untested", "retry")
FIELDS = ["run", "kind", "target", "why", "outcome", "note"]


def possible(tax: dict) -> list[str]:
    """Every entry a country can have."""
    return [f"modality/{k}/{s}" for k, v in tax["modalities"].items() for s in v.get("stages", tax["modality_axes"])] + \
           [f"treatment/{k}/{a}" for k in tax["areas"] for a in tax["treatment_axes"]]


def resting(searched: list[dict], log: list[dict], today: date) -> set[tuple[str, str]]:
    """Entries searched too recently to search again."""
    since = (today - timedelta(days=WAIT)).isoformat()
    out = {(r["iso3"], "/".join((r["dimension"], r["item"], r["axis"]))) for r in searched if r["searched_on"] >= since}
    return out | {tuple(r["target"].split(" ", 1)) for r in log if r["kind"] == "entry" and r["run"] >= since}


def ageing(cell: dict, today: date, shelf: dict[str, int]) -> bool:
    """Whether every record has lapsed or will within SOON days."""
    dates = [(e["record_date"], e["evidence_class"]) for e in cell["evidence"] if e["record_date"]]
    return bool(dates) and all((today + timedelta(days=SOON) - date.fromisoformat(d)).days > shelf[c] * 30.4 for d, c in dates)


def weight(iso3: str, entry: str, c: dict) -> float:
    """How likely a search is to find something: research on the same item, and what the country already makes or treats."""
    dimension, item, axis = entry.split("/")
    trials = c.get("trials", {}).get("modality" if dimension == "modality" else "area", {}).get(item, 0)
    neighbours = sum(k.startswith(f"{dimension}/") and x["tier"] in ("T1", "T2", "T3") for k, x in c.get("cells", {}).items())
    sites = c.get("decrs", {}).get("sites", 0) if dimension == "modality" else 0
    same = sum(k.startswith(f"{dimension}/{item}/") and x["tier"] in ("T1", "T2", "T3") for k, x in c.get("cells", {}).items())
    return min(trials, 100) + 3 * neighbours + min(sites, 50) + 25 * same - (40 if axis.startswith("clinical") else 0)


def by_region(found: list[tuple[float, str, str]], countries: dict[str, dict], turn: int) -> list[tuple[str, str]]:
    """The best entry of each region, then the second best of each, so large research countries do not fill every run.

    The region that goes first changes each week."""
    regions: dict[str, list] = {}
    for w, iso3, entry in sorted(found, key=lambda x: (-x[0], x[1], x[2])):
        regions.setdefault(countries[iso3].get("region", ""), []).append((iso3, entry))
    names = sorted(regions)
    names = names[turn % len(names):] + names[:turn % len(names)] if names else []
    return [regions[n][i] for i in range(max(map(len, regions.values()), default=0)) for n in names if i < len(regions[n])]


def choose(ranked: list[tuple[str, str, str]], limit: int, taken: list[dict], busy: Counter, run: str) -> None:
    for iso3, entry, why in ranked:
        if limit <= 0:
            return
        target = f"{iso3} {entry}"
        if busy[iso3] < PER_COUNTRY and target not in {t["target"] for t in taken}:
            taken.append({"run": run, "kind": "entry", "target": target, "why": why, "outcome": "", "note": ""})
            busy[iso3] += 1
            limit -= 1


def picks(countries: dict[str, dict], people: dict[str, int], tax: dict, priorities: list[dict], searched: list[dict],
          log: list[dict], leads: list[dict], today: date, elsewhere: list[dict] = ()) -> list[dict]:
    run, entries, rest = today.isoformat(), possible(tax), resting(searched, log, today)
    covered = {(r["iso3"], r["dimension"]) for r in elsewhere if r["until"] >= run}  # other work has these; ranked gaps still count
    blank, old = [], []
    for iso3, c in countries.items():
        if people.get(iso3, 0) < SMALL:
            continue
        for entry in entries:
            if (iso3, entry) in rest or (iso3, entry.split("/")[0]) in covered:
                continue
            cell = c.get("cells", {}).get(entry)
            if cell is None or cell["tier"] in ("NA", "T0"):
                blank.append((weight(iso3, entry, c), iso3, entry))
            elif ageing(cell, today, tax["shelf_life_months"]):
                old.append((people[iso3], iso3, entry))
    old.sort(key=lambda x: (-x[0], x[1], x[2]))
    wanted = [(r["iso3"], r["entry"], f"Ranked gap: {r['reason']}") for r in sorted(priorities, key=lambda r: int(r["rank"]))
              if (r["iso3"], r["entry"]) not in rest]
    taken: list[dict] = []
    busy: Counter = Counter()
    choose(wanted, PICKS["priority"], taken, busy, run)
    spare = PICKS["priority"] - len(taken)  # an empty or finished ranking hands its places to manufacturing
    for dimension, name, extra in (("modality", "manufacturing", spare), ("treatment", "treatment", 0)):
        choose([(i, e, "Blank, and related records suggest something to find")
                for i, e in by_region([b for b in blank if b[2].startswith(dimension)], countries, today.toordinal() // 7 * 5)],
               PICKS[name] + extra, taken, busy, run)
    choose([(i, e, "Every record has lapsed or will within two months") for _, i, e in old], PICKS["ageing"], taken, busy, run)
    open_leads = sorted((r for r in leads if r["status"] in LEADS_OPEN), key=lambda r: (r["last_checked"], r["lead"]))
    taken += [{"run": run, "kind": "source", "target": r["lead"], "why": f"Possible source: {r['would_fill']}", "outcome": "", "note": ""}
              for r in open_leads[:1]]
    taken.append({"run": run, "kind": "discover", "target": "new leads", "why": "Look for sources not yet on the list", "outcome": "", "note": ""})
    return taken


def main() -> None:
    import build  # here, so the tests can use picks() without building the site
    today = date.fromisoformat(sys.argv[1])
    people = json.loads((ROOT / "data" / "refreshed" / "population.json").read_text(encoding="utf-8"))["countries"]
    out = picks(build.build(today)["countries"], {k: v["value"] for k, v in people.items()}, taxonomy(), rows("search_priorities.csv"),
                rows("searched.csv"), rows("search_runs.csv"), rows("source_leads.csv"), today, rows("search_elsewhere.csv"))
    for r in out:
        print(f"{r['kind']:9} {r['target']:45} {r['why']}")
    if "--write" in sys.argv:
        path = CURATED / "search_runs" / f"{today}.csv"
        path.parent.mkdir(exist_ok=True)
        with open(path, "x", encoding="utf-8", newline="") as f:  # never overwrites a log
            w = csv.DictWriter(f, FIELDS, lineterminator="\n")
            w.writeheader()
            w.writerows(out)


if __name__ == "__main__":
    main()
