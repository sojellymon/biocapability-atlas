"""European Medicines Agency: centrally authorised human medicines, tallied by therapeutic area.

A central authorisation covers the whole EU, and the EEA states Iceland,
Liechtenstein and Norway, so each of the 30 countries gets the same counts. Nationally
authorised medicines are not in this file. Approved says nothing about available
or deliverable, or about where a medicine is made. Generics and biosimilars are
included in the totals and also counted on their own as `copies`.
"""
from __future__ import annotations

from collections import Counter
from collections.abc import Iterable

from common import get_json, matcher, now, save_refreshed, taxonomy

URL = "https://www.ema.europa.eu/en/documents/report/medicines-output-medicines_json-report_en.json"
EEA = ("AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE "
       "ISL LIE NOR").split()


def tally(medicines: Iterable[dict]) -> dict:
    areas = matcher(taxonomy()["areas"])
    total, counts, copies = 0, Counter(), Counter()
    for m in medicines:
        if m["category"] != "Human" or m["medicine_status"] != "Authorised":
            continue
        total += 1
        matched = [k for k, rx in areas.items() if rx.search(m["therapeutic_area_mesh"] or "")]
        counts.update(matched)
        if "Yes" in (m["generic"], m["biosimilar"]):
            copies.update(matched)
    return {"total": total, "area": counts, "copies": copies}


def main() -> None:
    report = get_json(URL)
    result = tally(report["data"])
    save_refreshed("ema.json", {
        "source_id": "ema_medicines",
        "data_as_of": report["meta"]["timestamp"][:10],
        "retrieved_at": now(),
        "countries": {iso3: result for iso3 in EEA} if result["total"] else {},
    }, size=lambda cs: sum(c["total"] for c in cs.values()))


if __name__ == "__main__":
    main()
