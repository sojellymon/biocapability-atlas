"""ClinicalTrials.gov: open drug and biologic trials, tallied by country.

Trials that test only devices, surgery, exercise, behaviour and the like are
counted separately as `other` and feed nothing else.

A trial counts once for every country where it lists a site. `home` counts the ones
whose sites are all in that country; the others are shared between countries. Modality and
therapeutic area come from keyword rules in taxonomy.json, so they are
indicative and say nothing about where a product is made.
"""
from __future__ import annotations

import time
import urllib.parse
from collections import Counter
from collections.abc import Iterable, Iterator

from common import country_lookup, get_json, matcher, now, save_refreshed, taxonomy

BASE = "https://clinicaltrials.gov/api/v2"
STATUSES = "RECRUITING|NOT_YET_RECRUITING|ENROLLING_BY_INVITATION|ACTIVE_NOT_RECRUITING"
FIELDS = "NCTId|OverallStatus|Phase|Condition|InterventionName|InterventionType|LeadSponsorClass|LocationCountry"
MEDICINES = {"DRUG", "BIOLOGICAL", "GENETIC", "COMBINATION_PRODUCT"}


def places(study: dict, lookup: dict[str, str]) -> tuple[set[str], set[str]]:
    """The countries where a trial lists a site: codes, and names the lookup does not know."""
    names = {(loc.get("country") or "").strip() for loc in study.get("protocolSection", {}).get("contactsLocationsModule", {}).get("locations", [])} - {""}
    return {lookup[n.lower()] for n in names if n.lower() in lookup}, {n for n in names if n.lower() not in lookup}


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
        here, strange = places(study, lookup)
        unknown.update(strange)
        if not here:
            continue
        interventions = p.get("armsInterventionsModule", {}).get("interventions", [])
        for iso3 in here:
            out.setdefault(iso3, {"total": 0, "home": 0, "recruiting": 0, "industry": 0, "other": 0,
                                  "phase": Counter(), "modality": Counter(), "area": Counter()})
        if not any(i.get("type") in MEDICINES for i in interventions):
            for iso3 in here:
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
        for iso3 in here:
            c = out[iso3]
            c["total"] += 1
            c["home"] += len(here) == 1 and not strange
            c["recruiting"] += recruiting
            c["industry"] += industry
            c["phase"][phase] += 1
            c["modality"].update(mods)
            c["area"].update(tas)
    return out, unknown


def spellings(values: Iterable[dict]) -> dict[str, str]:
    """How the registry itself writes each country, for links to its search. The commonest spelling, if it has several."""
    lookup, best = country_lookup(), {}
    for v in sorted(values, key=lambda v: -v["studiesCount"]):
        if iso3 := lookup.get(v["value"].lower()):
            best.setdefault(iso3, v["value"])
    return best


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
        "names": spellings(get_json(f"{BASE}/stats/field/values?fields=LocationCountry")[0]["topValues"]),
    }, size=lambda cs: sum(c["total"] + c.get("other", 0) for c in cs.values()))


if __name__ == "__main__":
    main()
