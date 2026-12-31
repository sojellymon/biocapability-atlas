"""ClinicalTrials.gov: open drug and biologic trials, tallied by country.

Trials that test only devices, surgery, exercise, behaviour and the like are
counted separately as `other` and feed nothing else.

A trial counts once for every country where it lists a site. Modality and
therapeutic area come from keyword rules in taxonomy.json, so they are
indicative and say nothing about where a product is made.
"""
from __future__ import annotations

import time
import urllib.parse
from collections import Counter
from collections.abc import Iterable, Iterator

from common import get_json, matcher, now, rows, save_refreshed, taxonomy

BASE = "https://clinicaltrials.gov/api/v2"
STATUSES = "RECRUITING|NOT_YET_RECRUITING|ENROLLING_BY_INVITATION|ACTIVE_NOT_RECRUITING"
FIELDS = "NCTId|OverallStatus|Phase|Condition|InterventionName|InterventionType|LeadSponsorClass|LocationCountry"
MEDICINES = {"DRUG", "BIOLOGICAL", "GENETIC", "COMBINATION_PRODUCT"}

# Registry spellings that differ from ours. The refresh prints any it cannot place.
ALIASES = {
    "korea, republic of": "KOR", "republic of korea": "KOR",
    "korea, democratic people's republic of": "PRK",
    "russian federation": "RUS", "iran, islamic republic of": "IRN", "syrian arab republic": "SYR",
    "turkey": "TUR", "turkey (türkiye)": "TUR", "viet nam": "VNM", "czech republic": "CZE",
    "moldova, republic of": "MDA", "macedonia, the former yugoslav republic of": "MKD",
    "former yugoslav republic of macedonia": "MKD", "swaziland": "SWZ",
    "côte d'ivoire": "CIV", "cote d'ivoire": "CIV", "ivory coast": "CIV",
    "côte d’ivoire": "CIV", "the bahamas": "BHS",
    "congo, the democratic republic of the": "COD", "congo": "COG", "the democratic republic of the congo": "COD",
    "democratic republic of the congo": "COD", "lao people's democratic republic": "LAO",
    "libyan arab jamahiriya": "LBY", "palestinian territories, occupied": "PSE", "palestinian territory, occupied": "PSE",
    "palestinian territories": "PSE", "the gambia": "GMB", "macau": "MAC", "burma": "MMR",
    "tanzania, united republic of": "TZA", "bolivia, plurinational state of": "BOL",
    "venezuela, bolivarian republic of": "VEN", "brunei darussalam": "BRN", "réunion": "REU", "reunion": "REU",
}


def country_lookup() -> dict[str, str]:
    return {r["name"].lower(): r["iso3"] for r in rows("countries.csv")} | ALIASES


def fetch() -> Iterator[dict]:
    token = ""
    while True:
        params = {
            "filter.overallStatus": STATUSES,
            "filter.advanced": "AREA[StudyType]INTERVENTIONAL",
            "fields": FIELDS,
            "pageSize": "1000",
        }
        if token:
            params["pageToken"] = token
        page = get_json(f"{BASE}/studies?{urllib.parse.urlencode(params)}")
        yield from page.get("studies", [])
        token = page.get("nextPageToken", "")
        if not token:
            return
        time.sleep(1)


def tally(studies: Iterable[dict]) -> tuple[dict[str, dict], Counter]:
    lookup, tax = country_lookup(), taxonomy()
    modalities, areas = matcher(tax["modalities"]), matcher(tax["areas"])
    out: dict[str, dict] = {}
    unknown: Counter = Counter()
    for study in studies:
        p = study.get("protocolSection", {})
        places = set()
        for loc in p.get("contactsLocationsModule", {}).get("locations", []):
            name = (loc.get("country") or "").strip()
            iso3 = lookup.get(name.lower())
            if iso3:
                places.add(iso3)
            elif name:
                unknown[name] += 1
        if not places:
            continue
        interventions = p.get("armsInterventionsModule", {}).get("interventions", [])
        for iso3 in places:
            out.setdefault(iso3, {"total": 0, "recruiting": 0, "industry": 0, "other": 0,
                                  "phase": Counter(), "modality": Counter(), "area": Counter()})
        if not any(i.get("type") in MEDICINES for i in interventions):
            for iso3 in places:
                out[iso3]["other"] += 1
            continue
        phases = p.get("designModule", {}).get("phases", [])
        phase = phases[-1] if phases else "NA"
        text = " | ".join(i.get("name", "") for i in interventions)
        conditions = " | ".join(p.get("conditionsModule", {}).get("conditions", []))
        mods = [k for k, rx in modalities.items() if rx.search(text)]
        tas = [k for k, rx in areas.items() if rx.search(conditions)]
        recruiting = p.get("statusModule", {}).get("overallStatus") == "RECRUITING"
        industry = p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}).get("class") == "INDUSTRY"
        for iso3 in places:
            c = out[iso3]
            c["total"] += 1
            c["recruiting"] += recruiting
            c["industry"] += industry
            c["phase"][phase] += 1
            c["modality"].update(mods)
            c["area"].update(tas)
    return out, unknown


def main() -> None:
    version = get_json(f"{BASE}/version")
    countries, unknown = tally(fetch())
    if unknown:
        print("Unplaced country names; add to ALIASES:", dict(unknown.most_common(30)))
    save_refreshed("trials.json", {
        "source_id": "ctgov",
        "data_as_of": version["dataTimestamp"][:10],
        "retrieved_at": now(),
        "countries": countries,
    }, size=lambda cs: sum(c["total"] + c.get("other", 0) for c in cs.values()))


if __name__ == "__main__":
    main()
