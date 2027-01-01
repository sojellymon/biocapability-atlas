"""International patent applications in pharmaceuticals and biotechnology, by where the inventors live.

The OECD counts applications filed through the international route (PCT) each year. Inventors in several countries
share one application, so counts are fractions. Patents show invention, not making or treating, so nothing here
feeds a tier or a band, and countries are never ranked by it.

    python pipelines/patents.py
"""
from __future__ import annotations

import csv
import io
from collections import defaultdict
from collections.abc import Iterable

from common import fetch, now, rows, save_refreshed

SPAN = 5  # years in each of the two periods compared
FIELDS = {"WIPO_16": "pharma", "WIPO_15": "biotech"}
# PCT applications, by application date and inventor's country. One route for every country, so no country counts more at its own office.
FILED = "https://sdmx.oecd.org/public/rest/data/OECD.STI.PIE,DSD_PATENTS@DF_PATENTS_WIPO,1.0/9P50_1.A.AP.PATN.APPLICATION...INVENTOR..WIPO_15+WIPO_16."


def tally(records: Iterable[dict[str, str]], known: set[str]) -> tuple[list[int], dict[str, dict]]:
    """Applications over the last five years and the five before. Places with none in either field and period are left out."""
    held: dict[tuple[str, str], dict[int, float]] = defaultdict(dict)
    for r in records:
        if r["OBS_VALUE"]:
            held[r["REF_AREA"], FIELDS[r["WIPO"]]][int(r["TIME_PERIOD"])] = float(r["OBS_VALUE"])
    last = max(y for v in held.values() for y in v)
    now_, before = range(last - SPAN + 1, last + 1), range(last - 2 * SPAN + 1, last - SPAN + 1)
    out: dict[str, dict] = {}
    for (iso3, field), v in sorted(held.items()):
        if iso3 in known and all(y in v for y in (*before, *now_)):  # a missing year is not a zero
            out.setdefault(iso3, {})[field] = [round(sum(v[y] for y in span), 1) for span in (before, now_)]
    return [before[0], before[-1], now_[0], now_[-1]], {k: c for k, c in out.items() if any(map(any, c.values()))}


def main() -> None:
    found = now()
    text = fetch(f"{FILED}?startPeriod={int(found[:4]) - 15}&format=csvfile", "text/csv", agent="statistics-reader/1.0").decode("utf-8-sig")
    records = list(csv.DictReader(io.StringIO(text)))
    if not records:
        raise SystemExit("patents: the OECD returned nothing; keeping the previous snapshot")
    years, countries = tally(records, {r["iso3"] for r in rows("countries.csv")})
    save_refreshed("patents.json", {"source_id": "oecd_patents", "data_as_of": str(years[-1]), "retrieved_at": found, "years": years, "countries": countries},
                   size=lambda cs: sum(map(len, cs.values())))


if __name__ == "__main__":
    main()
