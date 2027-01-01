"""Size of the pharmaceutical manufacturing industry (activity code C21), for a country's own page.

Money and jobs show how large the industry is, not which products or modalities it makes, so nothing here feeds a
tier or a band, and countries are never ranked by it. Figures that an office keeps confidential are left out, not guessed.

    python pipelines/industry.py eurostat|oecd
"""
from __future__ import annotations

import csv
import io
import sys
import time
from collections.abc import Iterable
from urllib.parse import urlencode

from common import fetch, get_json, now, rows, save_refreshed
from eurostat import PLACES, URL, cells

YEARS = 5  # older figures are not used
EUROSTAT = {"ENT_NR": "companies", "EMP_NR": "people", "EMP_MFG_PC": "people_share", "AV_MEUR": "value", "AV_MFG_PC": "value_share"}
OECD = "https://sdmx.oecd.org/public/rest/data/"
# Research spending by businesses, in US dollars adjusted for price levels, and people employed. STAN gets a new name each year: see docs/refresh-checklist.md.
RESEARCH = "OECD.STI.STP,DSD_RDS_BERD@DF_BERD_INDU/.A.B.BES._T._T._Z.C21..USD_PPP.V"
PEOPLE = "OECD.STI.PIE,DSD_STAN@DF_STAN_2025/A..C21.EMP..PS"
BASIS = {"MA": "research", "IO": "research_for"}  # by the firm's main activity, or by the industry the research serves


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


def oecd(research: Iterable[dict], people: Iterable[dict], known: set[str]) -> dict[str, dict]:
    """The latest figure per country and measure. Research is in millions of dollars, people are counted one by one."""
    out: dict[str, dict] = {}
    for key, size, r in [*((BASIS[r["CRITERIA"]], "6", r) for r in research if r["CRITERIA"] in BASIS), *(("people", "3", r) for r in people)]:
        if r["REF_AREA"] not in known or not r["OBS_VALUE"]:
            continue
        if r["UNIT_MULT"] != size:
            raise SystemExit("industry: an OECD figure is in another unit than expected; has the table changed?")
        held, year = out.setdefault(r["REF_AREA"], {}), int(r["TIME_PERIOD"])
        if year > held.get(key, {"year": 0})["year"]:
            value = float(r["OBS_VALUE"])
            held[key] = {"value": round(value * 1000) if key == "people" else round(value, 1), "year": year} | ({"estimate": True} if r["OBS_STATUS"] == "E" else {})
    return out


def read_oecd(known: set[str]) -> dict:
    found, tables = now(), []
    for path in (RESEARCH, PEOPLE):
        text = fetch(f"{OECD}{path}?startPeriod={int(found[:4]) - YEARS}&format=csvfile", "text/csv", agent="statistics-reader/1.0").decode("utf-8-sig")
        tables.append(list(csv.DictReader(io.StringIO(text))))
        if not tables[-1]:
            raise SystemExit("industry: the OECD returned nothing; keeping the previous snapshot")
        time.sleep(2)
    countries = oecd(*tables, known)
    return {"source_id": "oecd_industry", "data_as_of": str(max(x["year"] for c in countries.values() for x in c.values())), "retrieved_at": found, "countries": countries}


READERS = {"eurostat": ("industry_eurostat.json", read_eurostat), "oecd": ("industry_oecd.json", read_oecd)}

if __name__ == "__main__":
    name, reader = READERS[sys.argv[1]]
    save_refreshed(name, reader({r["iso3"] for r in rows("countries.csv")}), size=lambda cs: sum(map(len, cs.values())))
