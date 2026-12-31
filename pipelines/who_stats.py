"""WHO routine statistics: treatment that countries report giving, from the Global Health Observatory.

Each figure counts people treated, or the share reached, in one year. A figure above zero
becomes a `proxy` record: it shows the treatment is given in the country, not how good or
how widespread it is. A zero, or no figure, makes no record. WHO's modelled estimates and
figures it takes from other bodies are left out where it marks them, apart from the
WHO and UNICEF vaccination estimates, which are built on country reports for every country.
"""
from __future__ import annotations

import time

from common import get_json, now, rows, save_refreshed

URL = "https://ghoapi.azureedge.net/api/"
YEARS = 5  # older figures are not used
# Indicator code -> cell, and words for the summary. Medicines count as "available", services as "deliverable".
INDICATORS = {
    "WHS4_100": ("infect/deliverable", "{n}% of one-year-olds had three doses of a diphtheria, tetanus and pertussis vaccine in {year}, by WHO and UNICEF's estimate."),
    "WHS8_110": ("infect/deliverable", "{n}% of one-year-olds had a first dose of measles vaccine in {year}, by WHO and UNICEF's estimate."),
    "TB_c_mdr_tx": ("infect/deliverable", "Patients started on treatment for drug-resistant tuberculosis in {year}, as reported to WHO: {n}."),
    "HIV_0000000009": ("infect/available", "People on antiretroviral therapy for HIV in {year}, as reported to WHO: {n}."),
    "MALARIA_1STLINE_TREATED": ("infect/available", "Malaria cases treated with first-line medicines in {year}, as reported to WHO: {n}."),
    "HEPATITIS_HCV_TREATMENT_INITIATED_NUM": ("infect/available", "People who started treatment for chronic hepatitis C in {year}, as reported to WHO: {n}."),
    "HEPATITIS_HBV_TREATMENT_NUM": ("infect/available", "People on treatment for chronic hepatitis B in {year}, as reported to WHO: {n}."),
    "MDG_0000000025": ("maternal/deliverable", "{n}% of births in {year} were attended by skilled health staff, in figures WHO compiled from national sources."),
}


def reported(r: dict) -> bool:
    """False for WHO's modelled estimates, and for figures it credits to another body."""
    return r.get("Dim1") != "DATANATURE_MODELLED" and "ECDC" not in (r.get("Comments") or "")


def tally(answers: dict[str, list[dict]], known: set[str], this_year: int) -> dict[str, dict]:
    """The latest figure per country and indicator. The latest one decides: a zero is not replaced by an older figure."""
    out: dict[str, dict] = {}
    for code, records in answers.items():
        latest: dict[str, tuple[int, float]] = {}
        for r in records:
            iso3, year, value = r["SpatialDim"], r["TimeDim"], r["NumericValue"]
            if iso3 in known and value is not None and year and int(year) >= this_year - YEARS and reported(r):
                latest[iso3] = max(latest.get(iso3, (0, 0)), (int(year), value))
        for iso3, (year, value) in latest.items():
            if value > 0:
                out.setdefault(iso3, {})[code] = {"value": value, "year": year}
    return out


def main() -> None:
    answers = {}
    for code in INDICATORS:
        answers[code] = get_json(URL + code)["value"]
        if not answers[code]:
            raise SystemExit(f"who_stats: no rows for {code}; has the indicator code changed?")
        time.sleep(0.5)
    found = now()
    countries = tally(answers, {r["iso3"] for r in rows("countries.csv")}, int(found[:4]))
    for code in INDICATORS:
        if not any(code in c for c in countries.values()):
            raise SystemExit(f"who_stats: no usable figure for {code}; keeping the previous snapshot")
    save_refreshed("who_stats.json", {
        "source_id": "who_stats", "data_as_of": str(max(x["year"] for c in countries.values() for x in c.values())),
        "retrieved_at": found, "countries": countries,
    }, size=lambda cs: sum(map(len, cs.values())))


if __name__ == "__main__":
    main()
