"""Singapore's list of registered therapeutic products: where the medicines sold there are made.

HSA lists each product's makers with their countries, imports included, and notes the role of many of them in
brackets. The list of countries is not in the makers' order, so a maker's country is taken only when the entry has
one country, or when that firm's other entries all give the same single country.

A maker counts in two cases: the list states a production step for it ("stated"), or it is the only one left once
packers, sterilisers and makers of diluents or intermediates are set aside ("named"). The names of makers that count
are kept with their medicines; register_names.py makes them ready to show.
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Iterator

from common import country_lookup, now, save_refreshed
from kinds import codes, kinds, medicine, summarise
from national_approvals import singapore_register
from register_names import clean, gather

FRAGMENTS = {"methyl", "tetrakis"}  # what is left of a long chemical name once brackets go
SPELLINGS = {"indonesia rep of": "IDN", "slovak republic": "SVK", "vietnam soc rep of": "VNM", "hongkong, china": "HKG"}
VAGUE = {"european union", "serbia and montenegro"}  # no single country

PART = re.compile(r"(?:intermediate|blend|granul|diluent|sol?vent)[^;]*manufactur\w*", re.I)  # making a part of the product is not making the product
MAKING = re.compile(r"bulk (?:production|manufactur)|(?:manufactur\w*|mfg)[^()]* of (?:bulk product|tablets|pfs)|manufacture, qc|manufacture and primary|formulation(?:,| and| &)|\bfill(?!ed)|finished product manufactur|"
                    r"\b(?:drug product|dp) ?(?:and|&|\+|,|manufactur)|(?:^|[;:] |lyophili[sz]ed )(?:drug product|dp)(?: bulk)?$|finished tablets|lyophilisate manufactur|encapsulation|lyophilisation$|all steps", re.I)
OTHER = re.compile(r"packag|packing|diluent|sol?vent|\bwfi\b|water for injection|eluent|vehicle|intermediate|premix|granul|blend|extrudate|cryoprecipitate|fraction v\b|adjuvant|sterili[sz]|sterli|irradiat|"
                   r"testing only|milling|assembly|coating step|secondary|\blnps?\b|dispensing of drug substance|rhuph20", re.I)
INJECTED = re.compile(r"injection|infusion", re.I)


def role(maker: str) -> str | None:
    """"stated" if a production step is given, None if only another step is, "named" if neither."""
    said = " ; ".join(re.findall(r"[(\[]([^()\[\]]*)", maker))
    return "stated" if MAKING.search(PART.sub("intermediate", said) if not re.search(r"(?:drug product|dp) (?:&|and) solvent", said) else said) else None if OTHER.search(said) else "named"


def firm(maker: str) -> str:
    """The name alone, for matching one entry with another."""
    return re.sub(r"[^a-z0-9]+", " ", re.split(r"[(\[]", maker)[0].lower()).strip()


def places(r: dict, lookup: dict[str, str]) -> set[str]:
    """The entry's countries. Empty if any is vague or not recognised, so that nothing rests on half a list."""
    found = {SPELLINGS.get(p) or lookup.get(p) for p in listed(r["Countryofmanufacturer"])}
    return set() if None in found else found


def listed(cell: str | None) -> list[str]:
    return [p.strip().lower() for p in (cell or "").split("&&") if p.strip()]


def homes(rows: Iterable[dict], lookup: dict[str, str]) -> dict[str, str]:
    """The country of each firm whose one-country entries all agree."""
    seen: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        if len(where := places(r, lookup)) == 1:
            for m in listed(r["Manufacturer"]):
                seen[firm(m)] |= where
    return {name: next(iter(where)) for name, where in seen.items() if len(where) == 1}


def makers(r: dict, lookup: dict[str, str], home: dict[str, str]) -> dict[str, str]:
    """Country to "stated" or "named", for the makers that count."""
    where = places(r, lookup)
    roles = [(firm(m), how) for m in listed(r["Manufacturer"]) if (how := role(m))]
    if len(where) == 1:  # every firm is in the one country, so it does not matter which of them makes it
        return {next(iter(where)): "stated" if any(how == "stated" for _, how in roles) else "named"} if roles else {}
    alone = len({name for name, _ in roles}) == 1
    return {home[name]: how for name, how in sorted(roles, key=lambda x: x[1] == "stated") if home.get(name) in where and (how == "stated" or alone)}


def name_of(r: dict) -> str:
    """The active ingredients, each once, without strengths, brackets or 'equivalent to' notes."""
    parts = [re.split(r"\s*\(|\s\[|\s+(?:eqv|eq|equivalent|corresponding)\b|\s\d", p.strip().lower())[0].strip(" .,-") for p in (r["Activeingredients"] or "").split("&&")]
    return " and ".join(dict.fromkeys(" ".join(p.split()) for p in parts if re.search(r"[a-z]{3}", p) and p not in FRAGMENTS))


def items(r: dict) -> set[str]:
    return kinds(name_of(r), codes(r["ATCCode"]), bool(INJECTED.search(r["Dosageform"] or "")))


def tally(rows: list[dict], lookup: dict[str, str]) -> dict[str, dict]:
    """Medicines made in each country by modality, each counted once."""
    home = homes(rows, lookup)
    return summarise((iso3, item, how, medicine(name_of(r), codes(r["ATCCode"])), name_of(r))
                     for r in rows for iso3, how in makers(r, lookup, home).items() for item in items(r))


def named(rows: list[dict], lookup: dict[str, str]) -> Iterator[tuple]:
    """Each maker that counts, by name. In an entry with several firms, only one with a stated step is named."""
    home = homes(rows, lookup)
    for r in rows:
        where = places(r, lookup)
        printed = [(m.strip(), how) for m in (r["Manufacturer"] or "").split("&&") if m.strip() and (how := role(m.strip().lower()))]
        alone = len({firm(m) for m, _ in printed}) == 1
        for maker, how in printed:
            iso3 = next(iter(where)) if len(where) == 1 else home.get(firm(maker))
            if iso3 in where and (how == "stated" or alone):
                for item in items(r):
                    yield iso3, clean(re.split(r"[(\[](?!p\)|india)", maker, flags=re.I)[0], lookup), f"{item}/commercial_dp", how, name_of(r)


def main() -> None:
    as_of, rows = singapore_register()
    lookup = country_lookup()
    strange = {p for r in rows for p in listed(r["Countryofmanufacturer"])} - set(lookup) - set(SPELLINGS) - VAGUE
    print("singapore: places not recognised:", sorted(strange))
    save_refreshed("singapore_makers.json", {"source_id": "hsa_products", "data_as_of": as_of, "retrieved_at": now(), "countries": (counted := tally(rows, lookup)), "makers": gather(named(rows, lookup), counted)},
                   size=lambda cs: sum(x["medicines"] for c in cs.values() for x in c.values()))


if __name__ == "__main__":
    main()
