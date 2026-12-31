"""FDA DECRS: registered manufacturing sites per country. Site counts only: the file carries no modality.

FDA refuses scripted downloads, so this is run by hand on a file downloaded in a browser:
    python pipelines/decrs.py path/to/drls_reg.txt 2026-12-31
The date is the day FDA made the file. The file holds names, addresses and contact details:
never commit it. Only counts are saved.
"""
from __future__ import annotations

import csv
import re
import sys
from collections.abc import Iterable
from datetime import date

from common import now, rows, save_refreshed

API = "API MANUFACTURE"
OTHER = {"MANUFACTURE", "POSITRON EMISSION TOMOGRAPHY DRUG PRODUCTION"}
COUNTRY = re.compile(r"\(([A-Z]{3})\)\s*$")


def tally(lines: Iterable[str], known: set[str]) -> dict[str, dict[str, int]]:
    """Count sites that make something. Testing, packing, labelling and medicated-feed-only sites are left out."""
    out: dict[str, dict[str, int]] = {}
    for r in csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE):
        r = {k.strip(): v for k, v in r.items() if isinstance(k, str)}
        ops = {o.strip() for o in r["OPERATIONS"].split(";")}
        api, other = API in ops, bool(ops & OTHER)
        if not (api or other):
            continue
        found = COUNTRY.search(r["ADDRESS"])
        if not found or found[1] not in known:
            raise SystemExit("DECRS: a row has no known country code; has the format changed?")
        c = out.setdefault(found[1], {"sites": 0, "api": 0, "other": 0})
        c["sites"] += 1
        c["api"] += api
        c["other"] += other
    return out


def main(path: str, as_of: str) -> None:
    date.fromisoformat(as_of)
    with open(path, encoding="latin-1", newline="") as f:
        countries = tally(f, {r["iso3"] for r in rows("countries.csv")})
    save_refreshed("decrs.json", {
        "source_id": "fda_decrs", "data_as_of": as_of, "retrieved_at": now(), "countries": countries,
    }, size=lambda cs: sum(c["sites"] for c in cs.values()))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python pipelines/decrs.py path/to/drls_reg.txt YYYY-MM-DD")
    main(*sys.argv[1:])
