"""OpenAlex: research articles of the last 24 months, by modality and author country.

An article counts once for every country among its authors' institutions. Modality
comes from phrases in the title or abstract (`papers` in taxonomy.json). This shows
who publishes on a modality. It says nothing about manufacturing or treatment.
"""
from __future__ import annotations

import time
import urllib.parse
from datetime import date

from common import country_lookup, get_json, now, save_refreshed, taxonomy

URL = "https://api.openalex.org/works"
MONTHS = 24


def window(today: date) -> tuple[str, str]:
    """The last 24 whole months, so a partial month never skews a refresh."""
    end = today.year * 12 + today.month - 1
    start = end - MONTHS
    last = date.fromordinal(date(end // 12, end % 12 + 1, 1).toordinal() - 1)
    return date(start // 12, start % 12 + 1, 1).isoformat(), last.isoformat()


def counts(groups: list[dict], lookup: dict[str, str]) -> dict[str, int]:
    out = {}
    for g in groups:
        iso3 = lookup.get(g["key_display_name"].lower())
        if iso3:
            out[iso3] = out.get(iso3, 0) + g["count"]
        elif g["key_display_name"].lower() != "unknown":
            print("Unplaced country name; add to ALIASES:", g["key_display_name"], g["count"])
    return out


def query(start: str, end: str, phrases: list[str] | None = None) -> list[dict]:
    parts = ["type:article", f"from_publication_date:{start}", f"to_publication_date:{end}"]
    if phrases:
        parts.append("title_and_abstract.search:" + " OR ".join(f'"{p}"' for p in phrases))
    params = {"filter": ",".join(parts), "group_by": "authorships.countries", "per-page": "200"}
    time.sleep(1)
    return get_json(f"{URL}?{urllib.parse.urlencode(params)}")["group_by"]


def main() -> None:
    start, end = window(date.today())
    lookup = country_lookup()
    totals = counts(query(start, end), lookup)
    countries = {iso3: {"total": n, "modality": {}} for iso3, n in totals.items()}
    for key, m in taxonomy()["modalities"].items():
        if m.get("papers"):
            found = counts(query(start, end, m["papers"]), lookup)
            if not found:
                raise SystemExit(f"openalex: nothing found for {key}; has the search changed?")
            for iso3, n in found.items():
                countries.setdefault(iso3, {"total": 0, "modality": {}})["modality"][key] = n
    save_refreshed("openalex.json", {
        "source_id": "openalex", "data_as_of": end, "from": start, "retrieved_at": now(), "countries": countries,
    }, size=lambda cs: sum(sum(c["modality"].values()) for c in cs.values()))


if __name__ == "__main__":
    main()
