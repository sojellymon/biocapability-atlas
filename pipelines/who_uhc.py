"""WHO UHC service coverage index: latest year per country. Context, not capability."""
from __future__ import annotations

from common import get_json, now, rows, save_refreshed

URL = "https://ghoapi.azureedge.net/api/UHC_INDEX_REPORTED"


def latest(records: list[dict], known: set[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for r in records:
        iso3, year, value = r.get("SpatialDim"), r.get("TimeDim"), r.get("NumericValue")
        if iso3 not in known or year is None or value is None:
            continue
        if iso3 not in out or int(year) > out[iso3]["year"]:
            out[iso3] = {"value": round(value), "year": int(year)}
    return out


def main() -> None:
    countries = latest(get_json(URL)["value"], {r["iso3"] for r in rows("countries.csv")})
    if not countries:
        raise SystemExit("UHC: no usable rows; has the indicator code changed?")
    save_refreshed("uhc.json", {
        "source_id": "who_uhc",
        "data_as_of": str(max(c["year"] for c in countries.values())),
        "retrieved_at": now(),
        "countries": countries,
    })


if __name__ == "__main__":
    main()
