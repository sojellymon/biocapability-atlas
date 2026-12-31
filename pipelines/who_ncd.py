"""WHO NCD Country Capacity Survey: medicines and services governments report as generally available.

Governments answer Yes, No or Don't know for the public sector. Yes becomes a
`proxy` record: self-reported, and the area is inferred from the medicine or service
(insulin stands for metabolic, dialysis for renal). A No is kept in the snapshot and
quoted beside a Yes in the same cell. On its own it creates no cell, because the
survey asks what is general, not whether a treatment exists in the country at all.
"""
from __future__ import annotations

import time

from common import get_json, now, rows, save_refreshed

URL = "https://ghoapi.azureedge.net/api/NCD_CCS_"
# Cell -> indicator code suffix -> words for the summary. Medicines are "available", services "deliverable".
CELLS = {
    "metabolic/available": {"Insulin": "insulin", "Metformin": "metformin", "sulphonylurea": "sulphonylureas"},
    "cardio/available": {"Statins": "statins", "ACE": "ACE inhibitors", "betablockers": "beta blockers",
                         "CCBlkrs": "calcium channel blockers", "Thiazide": "thiazide diuretics"},
    "resp/available": {"Bronchodilators": "bronchodilators", "Steroid": "steroid inhalers",
                       "ComboInhaler": "budesonide-formoterol inhalers"},
    "cardio/deliverable": {"coronary": "coronary bypass or stenting", "thrombolytic": "thrombolytic therapy"},
    "renal/deliverable": {"dialysis": "dialysis", "renaltrans": "kidney transplantation"},
    "solid_onc/deliverable": {"cancer_surgery": "cancer surgery", "radio": "radiotherapy"},
    "haem_onc/deliverable": {"bone_marrow": "bone marrow transplantation"},
    "ophth/deliverable": {"photocoag": "retinal photocoagulation"},
}
ANSWERS = {"Yes": "yes", "No": "no"}


def tally(answers: dict[str, list[dict]], known: set[str]) -> tuple[int, dict[str, dict]]:
    """Yes and No answers per country and cell, from the latest survey round only."""
    year = max(int(r["TimeDim"]) for records in answers.values() for r in records)
    out: dict[str, dict] = {}
    for cell, codes in CELLS.items():
        for code, words in codes.items():
            for r in answers[code]:
                said = ANSWERS.get(r["Value"])
                if said and int(r["TimeDim"]) == year and r["SpatialDim"] in known:
                    out.setdefault(r["SpatialDim"], {}).setdefault(cell, {"yes": [], "no": []})[said].append(words)
    return year, out


def main() -> None:
    answers = {}
    for codes in CELLS.values():
        for code in codes:
            answers[code] = get_json(URL + code)["value"]
            if not answers[code]:
                raise SystemExit(f"who_ncd: no rows for {code}; has the indicator code changed?")
            time.sleep(0.5)
    year, countries = tally(answers, {r["iso3"] for r in rows("countries.csv")})
    save_refreshed("who_ncd.json", {
        "source_id": "who_ncd", "data_as_of": str(year), "retrieved_at": now(), "countries": countries,
    }, size=lambda cs: sum(len(a["yes"]) + len(a["no"]) for c in cs.values() for a in c.values()))


if __name__ == "__main__":
    main()
