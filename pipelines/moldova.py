"""Moldova's State Nomenclature of Medicines: where the medicines sold there are made, and what is approved.

The regulator (AMDM) lists every authorised medicine with its makers and their countries, imports included.
It never says which step a maker does, so a medicine counts only when one firm is listed: with several, any of
them may only pack, test or release it. Every manufacturing record is a proxy for that reason. That
firm's name is kept with its medicines; register_names.py makes it ready to show.
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from datetime import datetime, timedelta

from common import get_json, now, save_refreshed
from fda_labels import BROAD, NAMES, NEITHER
from register_names import clean, gather

PAGE = "https://nomenclator.amdm.gov.md/"
API = PAGE + "api/medicaments"
EXAMPLES = 3
COUNTRIES = {
    "ARG": "argentina", "ARM": "armenia", "AUT": "austria", "BEL": "belgia", "BGR": "bulgaria", "BIH": "bosnia şi herţegovina", "BLR": "republica belarus|belarus", "CAN": "canada",
    "CHE": "elveţia", "CHN": "china", "CYP": "cipru", "CZE": "cehia|republica cehă", "DEU": "germania", "DNK": "danemarca", "EGY": "egipt", "ESP": "spania", "EST": "estonia", "FIN": "finlanda",
    "FRA": "franţa", "GBR": "marea britanie", "GEO": "georgia", "GRC": "grecia", "HRV": "croaţia", "HUN": "ungaria", "IND": "india", "IRL": "irlanda", "IRN": "iran", "ISL": "islanda", "ITA": "italia",
    "JOR": "iordania", "JPN": "japonia", "KAZ": "kazahstan", "KOR": "coreea|republica coreea", "LTU": "lituania", "LVA": "letonia", "MDA": "republica moldova", "MEX": "mexic", "MKD": "r. macedonia de nord|republica macedonia de nord|macedonia",
    "MLT": "malta", "MNE": "muntenegru", "NLD": "olanda|ţările de jos", "NOR": "norvegia", "PAK": "pakistan", "POL": "polonia", "PRI": "puerto rico", "PRT": "portugalia", "ROU": "românia", "RUS": "rusia",
    "SRB": "serbia", "SVK": "slovacia", "SVN": "slovenia", "SWE": "suedia", "SYR": "siria", "TUR": "turcia", "UKR": "ucraina", "USA": "sua", "UZB": "uzbekistan", "VNM": "vietnam",
}
PLACES = {name: iso3 for iso3, names in COUNTRIES.items() for name in names.split("|")}
INJECTED = re.compile(r"injec|perfuz", re.I)
NOT_MEDICINE = re.compile(r"final bulk|\bbulk\b", re.I)
SOLVENT = re.compile(r"^(?:solvent|apă)\b|aqua|^apă", re.I)
MIXTURE = re.compile(r"^(?:combina|mono$|undefined$)|^$", re.I)
PLASMA = ("J06BA", "J06BB", "B05AA01", "B02BD")
MISPLACED = re.compile(r"^ilko\b", re.I)  # a Turkish firm the register places in India
TYPES_LEFT_OUT = ("homeopat", "din plante")


def place(maker: str) -> str | None:
    """The country after the last comma."""
    said = maker.rsplit(",", 1)[-1].strip().lower().replace("ț", "ţ").replace("ș", "ş")
    return PLACES.get(said)


def sole_maker(r: dict) -> str | None:
    """The country of the only firm listed. Repeats of one firm count as one; two firms give nothing."""
    firms = {f.strip().lower() for f in (r["firmaProducatoare"] or "").split(";") if f.strip()}
    return place(firms.pop()) if len(firms) == 1 else None


def name_of(r: dict) -> str:
    """The international name as printed, in Latin or Romanian. Mixtures name nothing."""
    inn = " ".join((r["dci"] or "").split()).lower()
    return "" if MIXTURE.search(inn) else inn


def medicines(listed: Iterable[dict]) -> Iterator[dict]:
    for r in listed:
        if (r["medicamentType"] or "").strip() not in TYPES_LEFT_OUT and not NOT_MEDICINE.search(f"{r['dci']} {r['denumireComerciala']} {r['formaFarmaceutica']}"):
            yield r


def items(r: dict) -> set[tuple[str, str]]:
    """The modality an entry shows for its maker, always as finished medicine. Nothing where the name does not give the type."""
    inn, code = re.sub(r"(?<=[a-z]{4})um\b", "", name_of(r)), (r["atc"] or "").upper()  # without the Latin ending
    if not inn or SOLVENT.search(inn) or SOLVENT.search(r["formaFarmaceutica"] or ""):
        return set()
    # Latin endings drop the final e of names such as semaglutide.
    special = next((k for k, rx in NAMES.items() if re.search(rx, inn) or re.search(rx, f"{inn}e")), None)
    plain = not special and not any(NEITHER.search(x) for x in (inn, f"{inn}a", f"{inn}e")) and not code.startswith(("J06", "J07", "L03", "B06AA", "V01"))
    if code.startswith("J07"):
        special = "mrna" if "meran" in inn or "arnm" in inn else "vaccine"
    elif code.startswith(("V09", "V10")):
        special = "radio"
    elif code.startswith(PLASMA) and not special and not re.search(r"alfa|beta|gamma|recombinant", inn):
        special = "plasma"
    out = {(special, "commercial_dp")} if special else set()
    if INJECTED.search(r["formaFarmaceutica"] or ""):
        out.add(("fillfinish", "commercial_dp"))
    elif plain:
        out.add(("sm_dp", "commercial_dp"))
    return out


def tally(listed: Iterable[dict]) -> dict[str, dict]:
    """Medicines made in each country by modality, counted once by international name."""
    held: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for r in medicines(listed):
        if iso3 := sole_maker(r):
            for item, axis in items(r):
                held[iso3][f"{item}/{axis}"].add(name_of(r))
    return {iso3: kept for iso3, cells in held.items() if (kept := {
        cell: {"medicines": len(names), "examples": sorted(names, key=lambda n: (len(n) < 5, len(n), n))[:EXAMPLES]}
        for cell, names in cells.items() if len(names) >= (2 if cell.split("/")[0] in BROAD else 1)})}


def named(listed: Iterable[dict]) -> Iterator[tuple]:
    """The only firm listed for each medicine, by name."""
    for r in medicines(listed):
        if iso3 := sole_maker(r):
            printed = next(f for f in r["firmaProducatoare"].split(";") if f.strip()).rsplit(",", 1)[0]
            for item, axis in items(r) if not (iso3 == "IND" and MISPLACED.search(printed)) else ():
                yield iso3, clean(printed, PLACES), f"{item}/{axis}", "named", name_of(r)


def register() -> tuple[str, list[dict]]:
    """The whole list, dated by its newest registration. Times are UTC, two or three hours behind Chișinău, so midnight there falls on the day before."""
    listed = get_json(API)
    newest = max(r["dataInregistrarii"] for r in listed if r["dataInregistrarii"] and r["dataInregistrarii"][:10] <= now()[:10])
    return min((datetime.fromisoformat(newest[:19]) + timedelta(hours=3)).date().isoformat(), now()[:10]), listed


def approved(listed: Iterable[dict]) -> Iterator[tuple[str, str]]:
    """(ATC code, international name) for each medicine."""
    for r in medicines(listed):
        if r["atc"]:
            yield r["atc"].strip().upper(), name_of(r)


def main() -> None:
    as_of, listed = register()
    strange = {f.rsplit(",", 1)[-1].strip() for r in listed for f in (r["firmaProducatoare"] or "").split(";") if f.strip() and not place(f)}
    print("moldova: places not recognised:", sorted(strange))
    save_refreshed("moldova_makers.json", {"source_id": "moldova_register", "data_as_of": as_of, "retrieved_at": now(), "countries": (counted := tally(listed)), "makers": gather(named(listed), counted)},
                   size=lambda cs: sum(x["medicines"] for c in cs.values() for x in c.values()))


if __name__ == "__main__":
    main()
