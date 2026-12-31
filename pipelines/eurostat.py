"""Eurostat: operations done, by country and year, as evidence that a treatment is delivered.

National health bodies report the number of operations. A number above zero becomes a `proxy`
record, because the disease area is inferred from the operation. It says nothing about waiting times,
quality or reach. Only the total of inpatients, day patients and outpatients is read.
"""
from __future__ import annotations

import time
from collections.abc import Iterator
from urllib.parse import urlencode

from common import get_json, now, rows, save_refreshed

URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
YEARS = 5  # older figures are not used
# (dataset, code of the operation or None if the dataset has only one) -> area, words for the summary, a caution. All are services, so "deliverable".
OPERATIONS = {
    ("hlth_co_proc3", "CM131-138"): ("ophth", "cataract operations", ""),
    ("hlth_co_proc3", "CM36_TRS"): ("cardio", "coronary angioplasties", ""),
    ("hlth_co_proc3", "CM361"): ("cardio", "heart bypass operations", ""),
    ("hlth_co_proc3", "CM410"): ("haem_onc", "stem cell transplants", " Most such transplants are for blood cancers, but some treat other diseases."),
    ("hlth_co_proc3", "CM5122_5123"): ("gastro", "gallbladder removals", ""),
    ("hlth_co_brhys", "CM85_MAS"): ("solid_onc", "total mastectomies", " Most are for breast cancer."),
    ("hlth_co_ces", None): ("maternal", "caesarean sections", ""),
}
# Eurostat's two-letter codes, for the countries that report. A code not listed here is printed, not guessed.
PLACES = dict(zip(
    "AT BE BG CH CY CZ DE DK EE EL ES FI FR HR HU IE IS IT LI LT LU LV MD ME MK MT NL NO PL PT RO RS SE SI SK TR UK AL BA XK UA GE".split(),
    "AUT BEL BGR CHE CYP CZE DEU DNK EST GRC ESP FIN FRA HRV HUN IRL ISL ITA LIE LTU LUX LVA MDA MNE MKD MLT NLD NOR POL PRT ROU SRB SWE SVN SVK TUR GBR ALB BIH XKX UKR GEO".split(),
    strict=True))


def query(dataset: str, code: str | None, **more: str) -> str:
    chosen = {"unit": "NR", "icha_hc": "TOT_PAT"} | ({"icd9cm": code} if code else {}) | more
    return f"{URL}{dataset}?{urlencode(chosen | {'lang': 'en'})}"


def cells(cube: dict) -> Iterator[tuple[str, int, float]]:
    """(country code, year, value) for each figure. The answer is a flat list of numbers, counted through every dimension in turn."""
    ids, sizes = cube["id"], cube["size"]
    codes = {i: sorted(c := cube["dimension"][i]["category"]["index"], key=c.get) for i in ids}
    fixed = [i for i, n in zip(ids, sizes) if n > 1 and i not in ("geo", "time")]
    if fixed:
        raise SystemExit(f"eurostat: more than one choice returned for {', '.join(fixed)}; has the dataset changed?")
    for place, value in cube["value"].items():
        left, at = int(place), {}
        for i, n in reversed(list(zip(ids, sizes))):
            left, k = divmod(left, n)
            at[i] = codes[i][k]
        yield at["geo"], int(at["time"]), value


def tally(cubes: dict[str, dict], known: set[str]) -> tuple[dict[str, dict], set[str]]:
    """The latest figure per country and operation, leaving out zeros, and any place codes not recognised."""
    out: dict[str, dict] = {}
    strange = set()
    for key, cube in cubes.items():
        latest: dict[str, tuple[int, float]] = {}
        for geo, year, value in cells(cube):
            if geo.startswith(("EU", "EA")):
                continue
            iso3 = PLACES.get(geo)
            if iso3 not in known:
                strange.add(geo)
            elif value is not None:
                latest[iso3] = max(latest.get(iso3, (0, 0)), (year, value))
        for iso3, (year, value) in latest.items():
            if value > 0:
                out.setdefault(iso3, {})[key] = {"value": value, "year": year}
    return out, strange


def main() -> None:
    found, cubes = now(), {}
    for dataset, code in OPERATIONS:
        cube = get_json(query(dataset, code, sinceTimePeriod=str(int(found[:4]) - YEARS)))
        if not cube.get("value"):
            raise SystemExit(f"eurostat: nothing returned for {dataset} {code or ''}; keeping the previous snapshot")
        cubes["/".join(filter(None, (dataset, code)))] = cube
        time.sleep(0.5)
    countries, strange = tally(cubes, {r["iso3"] for r in rows("countries.csv")})
    if strange:
        print(f"eurostat: places not recognised: {', '.join(sorted(strange))}")
    save_refreshed("eurostat.json", {
        "source_id": "eurostat", "data_as_of": str(max(x["year"] for c in countries.values() for x in c.values())),
        "retrieved_at": found, "countries": countries,
    }, size=lambda cs: sum(map(len, cs.values())))


if __name__ == "__main__":
    main()
