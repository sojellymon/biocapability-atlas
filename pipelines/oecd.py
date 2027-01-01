"""OECD health statistics: medicines used and operations done, by country and year.

National bodies report both to the OECD. A figure above zero becomes a `proxy` record, because the disease
area is inferred from the medicine group or the operation. Medicines count as "available", operations as
"deliverable". Neither says anything about waiting times, quality or reach.

Operations are also in Eurostat, from the same national returns, so the build leaves out any country Eurostat covers.
"""
from __future__ import annotations

import csv
import io
from collections.abc import Iterable

from common import fetch, now, rows, save_refreshed

URL = "https://sdmx.oecd.org/public/rest/data/OECD.ELS.HD,"
YEARS = 3  # older figures would be past their shelf life
# Medicine group by ATC code -> area, words for the summary.
MEDICINES = {
    "A10": ("metabolic", "diabetes medicines"),
    "C": ("cardio", "heart and circulation medicines"),
    "N06A": ("mental", "antidepressants"),
    "R03": ("resp", "asthma and COPD medicines"),
    "N06D": ("neuro", "dementia medicines"),
    "J01": ("infect", "antibiotics"),
    "A02B": ("gastro", "ulcer and reflux medicines"),
}
# Operation -> area, words, a caution.
OPERATIONS = {
    "CM131_138": ("ophth", "cataract operations", ""),
    "CM36_TRS": ("cardio", "coronary angioplasties", ""),
    "CM361": ("cardio", "heart bypass operations", ""),
    "CM410": ("haem_onc", "stem cell transplants", " Most such transplants are for blood cancers, but some treat other diseases."),
    "CM5122_5123": ("gastro", "gallbladder removals", ""),
    "CM85_MAS": ("solid_onc", "total mastectomies", " Most are for breast cancer."),
    "CM74_CAE": ("maternal", "caesarean sections", ""),
}


def query(kind: str, code: str, place: str = "", **more: str) -> str:
    """The address of one answer. The OECD wants every dimension of a table in the key, blank for all."""
    if kind == "medicines":
        path = f"HEALTH_PHMC@DF_PHMC_CONSUM,/{place}.PH_CON.DDD_10P3HB._Z.{code}"
    else:
        path = f"DSD_HEALTH_PROC@DF_SURG_PROC,/{place}.PRC.PRC+CS.{code}....._T+HBEDT........."
    return f"{URL}{path}?" + "&".join(f"{k}={v}" for k, v in (more | {"format": "csvfile"}).items())


def tally(kind: str, table: Iterable[dict], known: set[str]) -> tuple[dict[str, dict], set[str]]:
    """The latest figure per country and code, leaving out zeros, and any places not recognised.

    For operations the total is used, or inpatients alone where a country reports no total for that year.
    """
    out: dict[str, dict] = {}
    strange = set()
    for r in table:
        code = r["PHARMACEUTICAL" if kind == "medicines" else "MEDICAL_PROCEDURE"]
        if not r["OBS_VALUE"]:
            continue
        x = {"value": float(r["OBS_VALUE"]), "year": int(r["TIME_PERIOD"])}
        if r.get("UNIT_MULT") not in (None, "", "0"):
            raise SystemExit("oecd: a figure is given in thousands or millions; has the table changed?")
        if kind == "operations":
            which = (r["MODE_PROVISION"], r["UNIT_MEASURE"])
            if which not in (("_T", "PRC"), ("HBEDT", "CS")):
                continue
            if which[0] == "HBEDT":
                x["inpatients"] = True
        if r["REF_AREA"] not in known:
            strange.add(r["REF_AREA"])
            continue
        if "D" in (r["OBS_STATUS"], r.get("OBS_STATUS2")):
            x["differs"] = True
        mine = out.setdefault(r["REF_AREA"], {})
        old = mine.get(code)
        if old is None or (x["year"], "inpatients" not in x) > (old["year"], "inpatients" not in old):
            mine[code] = x
    return {iso3: kept for iso3, v in out.items() if (kept := {k: x for k, x in v.items() if x["value"] > 0})}, strange


def main() -> None:
    found = now()
    since = str(int(found[:4]) - YEARS)
    known, countries = {r["iso3"] for r in rows("countries.csv")}, {}
    for kind, codes in (("medicines", MEDICINES), ("operations", OPERATIONS)):
        text = fetch(query(kind, "+".join(codes), startPeriod=since), "text/csv", agent="statistics-reader/1.0").decode("utf-8-sig")
        got, strange = tally(kind, csv.DictReader(io.StringIO(text)), known)
        if not got:
            raise SystemExit(f"oecd: nothing returned for {kind}; keeping the previous snapshot")
        if strange:
            print(f"oecd: places not recognised: {', '.join(sorted(strange))}")
        for iso3, figures in got.items():
            countries.setdefault(iso3, {})[kind] = figures
    save_refreshed("oecd.json", {
        "source_id": "oecd_health", "data_as_of": str(max(x["year"] for c in countries.values() for k in c.values() for x in k.values())),
        "retrieved_at": found, "countries": countries,
    }, size=lambda cs: sum(len(k) for c in cs.values() for k in c.values()))


if __name__ == "__main__":
    main()
