"""World Bank: the income group of each country, to compare countries of similar means.

The World Bank resets the groups every 1 July and the API gives only the current ones, without a date.
"""
from __future__ import annotations

from datetime import date

from common import get_json, now, rows, save_refreshed

URL = "https://api.worldbank.org/v2/country?format=json&per_page=400"
GROUPS = {"LIC": "low-income", "LMC": "lower-middle-income", "UMC": "upper-middle-income", "HIC": "high-income"}


def in_force(today: date) -> str:
    """The 1 July on which the current groups took effect."""
    return f"{today.year if today >= date(today.year, 7, 1) else today.year - 1}-07-01"


def groups(records: list[dict], known: set[str]) -> dict[str, dict]:
    return {r["id"]: {"group": GROUPS[r["incomeLevel"]["id"]]} for r in records if r["id"] in known and r["incomeLevel"]["id"] in GROUPS}


def main() -> None:
    meta, records = get_json(URL)
    if meta["pages"] != 1:
        raise SystemExit("income: more than one page; raise per_page")
    save_refreshed("income.json", {
        "source_id": "wb_income", "data_as_of": in_force(date.today()), "retrieved_at": now(),
        "countries": groups(records, {r["iso3"] for r in rows("countries.csv")}),
    })


if __name__ == "__main__":
    main()
