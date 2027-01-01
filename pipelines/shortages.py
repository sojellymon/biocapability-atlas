"""Medicine shortages that regulators report now, for the medicine pages.

Each list covers its own market only. A shortage says nothing about where a medicine is made, and a medicine
with no entry can still be short. Nothing here feeds a tier or a band.

    python pipelines/shortages.py fda|ema
"""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from collections.abc import Iterable
from datetime import datetime
from urllib.parse import urlencode

from common import get_json, now, save_refreshed

FDA = "https://api.fda.gov/drug/shortages.json"
FDA_PAGE = "https://www.accessdata.fda.gov/scripts/drugshortages/dsp_ActiveIngredientDetails.cfm?"


EMA = "https://www.ema.europa.eu/en/documents/report/shortages-output-json-report_en.json"


def iso(text: str, pattern: str) -> str:
    return datetime.strptime(text, pattern).strftime("%Y-%m-%d") if text else ""


def fda(records: Iterable[dict]) -> list[dict]:
    """One entry for each medicine and form in shortage, with how many of its packs the makers say are unavailable."""
    found: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        if r["status"] == "Current":
            found[" ".join(r["generic_name"].split())].append(r)
    return [{"name": name, "since": min(iso(r["initial_posting_date"], "%m/%d/%Y") for r in packs), "updated": max(iso(r["update_date"], "%m/%d/%Y") for r in packs),
             "packs": len(packs), "out": sum(bool(re.match(r"un\w*ailable", r.get("availability") or "", re.I)) for r in packs),
             "url": FDA_PAGE + urlencode({"AI": name, "st": "c"})} for name, packs in sorted(found.items())]


def read_fda() -> dict:
    records, total = [], 1
    while len(records) < total:
        page = get_json(f"{FDA}?limit=1000&skip={len(records)}")
        total = page["meta"]["results"]["total"]
        if not page["results"]:
            break
        records += page["results"]
    return {"source_id": "fda_shortages", "data_as_of": page["meta"]["last_updated"], "retrieved_at": now(), "countries": {"USA": {"read": len(records)}}, "shortages": fda(records)}


def ema(records: Iterable[dict]) -> list[dict]:
    """Ongoing shortages handled at EU level. One entry can name several substances, each with its own page."""
    found = []
    for r in records:
        if r["category"] == "Human" and r["supply_shortage_status"] == "Shortage ongoing":
            first = iso(r["first_published_date"], "%d/%m/%Y")
            found.append({"name": r["medicine_affected"].strip(), "substances": [s.strip() for s in r["international_non_proprietary_name_inn_or_common_name"].split(";") if s.strip()],
                          "since": first, "updated": iso(r["last_updated_date"], "%d/%m/%Y") or first, "url": r["shortage_url"]})
    return sorted(found, key=lambda x: x["name"])


def read_ema() -> dict:
    file = get_json(EMA)
    return {"source_id": "ema_shortages", "data_as_of": file["meta"]["timestamp"][:10], "retrieved_at": now(), "countries": {"EU": {"read": len(file["data"])}}, "shortages": ema(file["data"])}


READERS = {"fda": ("shortages_fda.json", read_fda), "ema": ("shortages_ema.json", read_ema)}

if __name__ == "__main__":
    name, reader = READERS[sys.argv[1]]
    save_refreshed(name, reader(), size=lambda cs: sum(c["read"] for c in cs.values()))
