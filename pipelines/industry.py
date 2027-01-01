"""Size of the pharmaceutical manufacturing industry (activity code C21), for a country's own page.

Money and jobs show how large the industry is, not which products or modalities it makes, so nothing here feeds a
tier or a band, and countries are never ranked by it. Figures that an office keeps confidential are left out, not guessed.

    python pipelines/industry.py eurostat
"""
from __future__ import annotations

import sys
import time
from urllib.parse import urlencode

from common import get_json, now, rows, save_refreshed
from eurostat import PLACES, URL, cells

YEARS = 5  # older figures are not used
EUROSTAT = {"ENT_NR": "companies", "EMP_NR": "people", "EMP_MFG_PC": "people_share", "AV_MEUR": "value", "AV_MFG_PC": "value_share"}


def eurostat(cubes: dict[str, dict], known: set[str]) -> tuple[dict[str, dict], set[str]]:
    """The latest published figure per country and measure, marked where Eurostat flags it as an estimate."""
    out: dict[str, dict] = {}
    strange = set()
    for code, cube in cubes.items():
        flags = {(geo, year): flag for geo, year, flag in cells(cube | {"value": cube.get("status") or {}})}
        for geo, year, value in cells(cube):
            if geo.startswith(("EU", "EA")) or value is None:
                continue
            if (iso3 := PLACES.get(geo)) not in known:
                strange.add(geo)
                continue
            held = out.setdefault(iso3, {})
            if year > held.get(EUROSTAT[code], {"year": 0})["year"]:
                held[EUROSTAT[code]] = {"value": value, "year": year} | ({"estimate": True} if "e" in flags.get((geo, year), "") else {})
    return out, strange


def read_eurostat(known: set[str]) -> dict:
    found, cubes = now(), {}
    for code in EUROSTAT:
        cubes[code] = get_json(f"{URL}sbs_ovw_act?{urlencode({'nace_r2': 'C21', 'indic_sbs': code, 'lang': 'en', 'sinceTimePeriod': int(found[:4]) - YEARS})}")
        if not cubes[code].get("value"):
            raise SystemExit(f"industry: nothing returned for {code}; keeping the previous snapshot")
        time.sleep(0.5)
    countries, strange = eurostat(cubes, known)
    if strange:
        print(f"industry: places not recognised: {', '.join(sorted(strange))}")
    return {"source_id": "eurostat_industry", "data_as_of": str(max(x["year"] for c in countries.values() for x in c.values())), "retrieved_at": found, "countries": countries}


READERS = {"eurostat": ("industry_eurostat.json", read_eurostat)}

if __name__ == "__main__":
    name, reader = READERS[sys.argv[1]]
    save_refreshed(name, reader({r["iso3"] for r in rows("countries.csv")}), size=lambda cs: sum(map(len, cs.values())))
