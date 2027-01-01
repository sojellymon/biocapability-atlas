"""ClinicalTrials.gov: drug and biologic trials started in each of the last ten full years, by country.

A trial counts once for every country where it lists a site, in the year it started.
`home` counts the trials whose sites are all in that country. The rest are shared between
countries, and joining them says something different about a country from running its own.
Withdrawn trials never enrolled anyone, so they are left out. The count covers trials
of any other status, unlike trials.json, which covers open trials only.
"""
from __future__ import annotations

import time
import urllib.parse
from collections import Counter
from collections.abc import Iterable, Iterator
from datetime import date

from common import country_lookup, get_json, now, save_refreshed
from ctgov import BASE, MEDICINES, places

YEARS = 10


def window(as_of: str) -> list[int]:
    """The last ten calendar years that had ended by the registry's own date."""
    d = date.fromisoformat(as_of)
    last = d.year if (d.month, d.day) == (12, 31) else d.year - 1
    return list(range(last - YEARS + 1, last + 1))


def fetch(year: int) -> Iterator[dict]:
    kinds = " OR ".join(f"AREA[InterventionType]{k}" for k in sorted(MEDICINES))
    params = {
        "filter.advanced": f"AREA[StudyType]INTERVENTIONAL AND AREA[StartDate]RANGE[{year}-01-01,{year}-12-31] AND ({kinds}) AND NOT AREA[OverallStatus]WITHDRAWN",
        "fields": "NCTId|LocationCountry", "pageSize": "1000",
    }
    while True:
        page = get_json(f"{BASE}/studies?{urllib.parse.urlencode(params)}")
        yield from page.get("studies", [])
        if not page.get("nextPageToken"):
            return
        params["pageToken"] = page["nextPageToken"]
        time.sleep(1)


def tally(studies: Iterable[dict], lookup: dict[str, str]) -> tuple[Counter, Counter]:
    """All trials by country, and the ones with sites in that country only."""
    every: Counter = Counter()
    home: Counter = Counter()
    for s in studies:
        here, strange = places(s, lookup)
        every.update(here)
        if len(here) == 1 and not strange:
            home.update(here)
    return every, home


def main() -> None:
    as_of, lookup = get_json(f"{BASE}/version")["dataTimestamp"][:10], country_lookup()
    years = window(as_of)
    by_year = {y: tally(fetch(y), lookup) for y in years}
    if not all(every for every, _ in by_year.values()):
        raise SystemExit("trends: a year came back empty; keeping the previous snapshot")
    save_refreshed("trends.json", {
        "source_id": "ctgov", "data_as_of": as_of, "retrieved_at": now(), "years": years,
        "countries": {iso3: {"started": [by_year[y][0][iso3] for y in years], "home": [by_year[y][1][iso3] for y in years]}
                      for iso3 in sorted(set().union(*(every for every, _ in by_year.values())))},
    }, size=lambda cs: sum(sum(c["started"]) for c in cs.values()))


if __name__ == "__main__":
    main()
