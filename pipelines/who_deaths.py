"""WHO's estimates of the share of deaths from broad causes, to set beside what a country's trials study.

Deaths are not the same as need: illness that disables without killing does not show. The estimates are WHO's own
modelling. They appear on a country's own page only and feed no tier or band.

One year serves every country: the latest that covers most of them. In January 2027 that was 2019. WHO also gives 2020
and 2021, but for 72 countries only, and those years carry the pandemic.
"""
from __future__ import annotations

from collections import defaultdict

from common import get_json, now, rows, save_refreshed

URL = "https://ghoapi.azureedge.net/api/NCDMORTPERCENT?$filter=Dim1%20eq%20'SEX_BTSX'%20and%20Dim2%20ne%20null"
ENOUGH = 150  # countries a year must cover to be used
# WHO cause -> short key, label, and the trial areas nearest to it. Causes with no matching area are left out.
CAUSES = {
    "GHECAUSES_GHE061": ("cancer", "Cancers", ["solid_onc", "haem_onc"]),
    "GHECAUSES_GHE110": ("cardio", "Cardiovascular diseases", ["cardio"]),
    "GHECAUSES_GHE010": ("infect", "Infections, and conditions of mothers, newborns and nutrition", ["infect", "maternal"]),
    "GHECAUSES_GHE117": ("resp", "Chronic respiratory diseases", ["resp"]),
    "GHECAUSES_GHE080": ("diabetes", "Diabetes", ["metabolic"]),
}


def tally(records: list[dict], known: set[str]) -> tuple[int, dict[str, dict]]:
    """Each country's shares in the latest year that covers most countries."""
    covered = defaultdict(set)
    for r in records:
        covered[int(r["TimeDim"])].add(r["SpatialDim"])
    year = max(y for y, places in covered.items() if len(places) >= ENOUGH)
    out: dict[str, dict] = {}
    for r in records:
        if r["SpatialDim"] in known and int(r["TimeDim"]) == year and r["Dim2"] in CAUSES and r["NumericValue"] is not None:
            out.setdefault(r["SpatialDim"], {})[CAUSES[r["Dim2"]][0]] = round(r["NumericValue"] / 100, 4)
    return year, {k: v for k, v in out.items() if len(v) == len(CAUSES)}


def main() -> None:
    year, countries = tally(get_json(URL)["value"], {r["iso3"] for r in rows("countries.csv")})
    save_refreshed("who_deaths.json", {"source_id": "who_deaths", "data_as_of": str(year), "retrieved_at": now(), "countries": countries})


if __name__ == "__main__":
    main()
