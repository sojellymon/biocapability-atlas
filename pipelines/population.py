"""World Bank: latest mid-year population per country, for figures per million people."""
from __future__ import annotations

from common import get_json, now, rows, save_refreshed

URL = "https://api.worldbank.org/v2/country/all/indicator/SP.POP.TOTL?format=json&mrnev=1&per_page=500"


def latest(records: list[dict], known: set[str]) -> dict[str, dict]:
    """Regional totals have codes of their own, so they fall out here."""
    return {r["countryiso3code"]: {"value": int(r["value"]), "year": int(r["date"])}
            for r in records if r["countryiso3code"] in known and r["value"]}


def main() -> None:
    meta, records = get_json(URL)
    if meta["pages"] != 1:
        raise SystemExit("population: more than one page; raise per_page")
    countries = latest(records, {r["iso3"] for r in rows("countries.csv")})
    save_refreshed("population.json", {
        "source_id": "wb_population",
        "data_as_of": str(max((c["year"] for c in countries.values()), default="")),
        "retrieved_at": now(),
        "countries": countries,
    })


if __name__ == "__main__":
    main()
