"""openFDA drug labels: countries named as the place of manufacture on US prescription labels.

Only two kinds of statement count: "Made in X" or "Manufactured in X", and "Product of X".
The first usually describes the finished medicine and is read as drug product. The
second is a customs origin, which usually follows the active ingredient, and is read as
drug substance. Both readings are inferences, so every record is a `proxy`.

Medicines are counted once by generic name, however many firms relabel them. Labels
not revised in the last 24 months are left out. Many labels name no country, so a
missing country means nothing. No company or address is kept.
"""
from __future__ import annotations

import re
import time
import unicodedata
import urllib.error
import urllib.parse
from collections.abc import Iterable
from datetime import date

from common import get_json, now, rows, save_refreshed

URL = "https://api.fda.gov/drug/label.json"
MONTHS = 24
PAUSE = 0.3  # the open limit is 240 requests a minute and 1,000 a day
KINDS = 'openfda.product_type.exact:("HUMAN PRESCRIPTION DRUG" OR "PLASMA DERIVATIVE" OR "CELLULAR THERAPY")'
PLASMA = 'openfda.product_type.exact:"PLASMA DERIVATIVE"'
INJECTED = ("openfda.route.exact:(INTRAVENOUS OR SUBCUTANEOUS OR INTRAMUSCULAR OR INTRAVITREAL OR INTRATHECAL OR EPIDURAL OR INTRADERMAL "
            'OR "INTRA-ARTICULAR" OR INFILTRATION OR PERINEURAL)')
PHRASES = {"commercial_dp": ("made in", "manufactured in"), "commercial_ds": ("product of",)}
PACKAGING = ("bags made in", "bag made in", "containers made in")  # says where the bag was made, not the medicine
SKIP = {"GEO", "JEY"}  # Georgia is also a US state, Jersey is also New Jersey
SPELLINGS = {
    "GBR": ["united kingdom", "uk", "u.k.", "great britain", "england", "scotland", "wales", "northern ireland"],
    "USA": ["usa", "u.s.a.", "united states", "the united states", "the usa", "the u.s.a."],
    "KOR": ["korea", "south korea", "republic of korea"],
    "CHN": ["china", "p.r. china", "pr china"],
    "NLD": ["netherlands", "the netherlands", "holland"],
    "CZE": ["czech republic", "the czech republic", "czechia"],
    "TUR": ["turkey", "turkiye"],
    "VNM": ["vietnam", "viet nam"],
}
# Biologics and other special modalities, by the way their generic names are built. First match wins.
NAMES = {
    "adc": r"vedotin|deruxtecan|govitecan|emtansine|ravtansine|soravtansine|tesirine|ozogamicin|mafodotin",
    "mab_mamm": r"mab\b|antihemophilic factor.*recombinant",
    "oligo": r"(siran|nersen)\b",
    "peptide": r"glutide\b|tirzepatide|octreotide|lanreotide|leuprolide|teriparatide|oxytocin|vasopressin|bivalirudin|glucagon|icatibant|ganirelix|cetrorelix|glatiramer|setmelanotide",
    "protein_micro": r"\binsulin|grastim\b|somatropin",
    "vector": r"parvovec",
    "cell_allo": r"omidubicel|tabelecleucel|donislecel",
    "cell_auto": r"leucel\b|autotemcel",
}
NEITHER = re.compile(r"alfa\b|\bbeta\b|cept\b|ase\b|toxin|globulin|albumin|heparin|allergen|extract|pollen|cel\b|^(water|oxygen|nitrogen|air|helium|carbon dioxide)\b", re.I)
BROAD = {"sm_api", "sm_dp", "fillfinish"}  # one stray phrase must not make a country a producer


def since(today: date) -> str:
    n = today.year * 12 + today.month - 1 - MONTHS
    return f"{n // 12}{n % 12 + 1:02d}01"


def plain(name: str) -> str:
    """openFDA refuses accents."""
    return unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()


def spellings(iso3: str) -> list[str]:
    return SPELLINGS.get(iso3) or [plain(r["name"]) for r in rows("countries.csv") if r["iso3"] == iso3]


def search(places: list[str], phrases: Iterable[str], start: str, extra: str = "") -> str:
    said = " OR ".join(f'"{p} {s}"' for p in phrases for s in places)
    packaging = " OR ".join(f'"{p}"' for p in PACKAGING)
    return f"{KINDS} AND ({said}) AND NOT ({packaging}) AND effective_time:[{start} TO 30000101]" + (f" AND {extra}" if extra else "")


def naming(medicines: Iterable[str]) -> str:
    """Limits a search to labels for these medicines, so a record's link shows the ones it names."""
    return "openfda.generic_name:(" + " OR ".join('"' + plain(m).replace('"', "") + '"' for m in medicines) + ")"


def ask(query: str, **more: str | int) -> dict:
    """openFDA answers 404 when nothing matches."""
    time.sleep(PAUSE)
    try:
        return get_json(f"{URL}?{urllib.parse.urlencode({'search': query, **more})}")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {"results": []}
        raise


def names(query: str) -> set[str]:
    return {r["term"].strip(" ,").lower() for r in ask(query, count="openfda.generic_name.exact", limit=1000)["results"]}


def classify(axis: str, everything: set[str], injected: set[str], plasma: set[str]) -> dict[str, set[str]]:
    """Medicines per modality for one country and one kind of statement."""
    out: dict[str, set[str]] = {}
    for name in everything:
        special = next((k for k, rx in NAMES.items() if re.search(rx, name)), "plasma" if name in plasma else None)
        if special:
            out.setdefault(special, set()).add(name)
        if axis == "commercial_dp" and name in injected:
            out.setdefault("fillfinish", set()).add(name)
        elif not special and not NEITHER.search(name):
            out.setdefault("sm_dp" if axis == "commercial_dp" else "sm_api", set()).add(name)
    return {k: v for k, v in out.items() if len(v) > 1 or k not in BROAD}


def main() -> None:
    start, countries, as_of = since(date.today()), {}, ""
    for r in rows("countries.csv"):
        iso3 = r["iso3"]
        if iso3 in SKIP:
            continue
        places = spellings(iso3)
        first = ask(search(places, [p for ps in PHRASES.values() for p in ps], start), limit=1)
        if not first["results"]:
            continue
        as_of = first["meta"]["last_updated"]
        cells = {}
        for axis, phrases in PHRASES.items():
            everything = names(search(places, phrases, start))
            if not everything:
                continue
            sets = [names(search(places, phrases, start, only)) for only in (INJECTED, PLASMA)]
            for item, found in classify(axis, everything, *sets).items():
                cells[f"{item}/{axis}"] = {"medicines": len(found), "examples": sorted(found, key=lambda n: (len(n), n))[:3]}
        if cells:
            countries[iso3] = cells
    save_refreshed("fda_labels.json", {
        "source_id": "openfda_labels", "data_as_of": as_of, "from": start, "retrieved_at": now(), "countries": countries,
    }, size=lambda cs: sum(x["medicines"] for c in cs.values() for x in c.values()))


if __name__ == "__main__":
    main()
