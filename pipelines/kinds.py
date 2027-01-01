"""What a medicine on a national register shows about its maker, always as finished medicine.

Shared by the registers that give an ATC code, a name in English and a dosage form. Registers in other languages have
rules of their own in ukraine.py, moldova.py and colombia_makers.py.
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable

from fda_labels import BROAD, NAMES, NEITHER

EXAMPLES = 3
PLASMA = ("J06BA", "J06BB", "B05AA01", "B02BD")
NOT_CHEMICAL = ("J06", "J07", "L03", "B06AA", "V01", "V09", "V10", "A07FA", "A09AA", *PLASMA)  # antisera, vaccines, immune stimulants, enzymes, allergens, tracers, live bacteria
FULL_CODE = re.compile(r"[A-Z]\d\d[A-Z]{2}\d\d")


def codes(cell: str | None) -> list[str]:
    return [c for c in re.sub(r"[ .\[\]]", "", cell or "").upper().replace("&&", ";").replace(",", ";").split(";") if c]


def kinds(name: str, atc: list[str], injected: bool) -> set[str]:
    """The modalities. Nothing where neither the code nor the name gives the type."""
    special = next((k for k, rx in NAMES.items() if re.search(rx, name)), None)
    plain = bool(name) and not special and not NEITHER.search(name) and not any(c.startswith(NOT_CHEMICAL) for c in atc)
    if any(c.startswith("J07") and not c.startswith("J07AX") for c in atc):  # J07AX also holds tablets of killed bacteria
        special = "mrna" if "meran" in name or "mrna" in name else "vaccine"
    elif any(c.startswith(("V09", "V10")) for c in atc):
        special = "radio"
    elif not special and any(c.startswith(PLASMA) for c in atc) and not re.search(r"alfa|beta|gamma|recombinant|rdna", name):
        special = "plasma"
    out = {special} if special else set()
    if injected:
        out.add("fillfinish")
    elif plain:
        out.add("sm_dp")
    return out


def medicine(name: str, atc: list[str]) -> str:
    """What counts as one medicine: the full ATC code, so that two salts count once, or the name where there is none."""
    return atc[0] if atc and FULL_CODE.fullmatch(atc[0]) else name


def shown(names: Iterable[str]) -> list[str]:
    """A few short, plain names. Strains and antigens say little to a reader."""
    return sorted({n for n in names if n}, key=lambda n: (len(n) < 5, n.count(" and "), len(n), n))[:EXAMPLES]


def summarise(found: Iterable[tuple[str, str, str, str, str]]) -> dict[str, dict]:
    """Counts by country and entry, from (country, modality, "stated" or "named", medicine, name to show).

    Only stated medicines are counted where there are enough of them, since they are the firmer record.
    """
    held: dict[str, dict[str, dict[str, dict[str, str]]]] = defaultdict(lambda: defaultdict(lambda: {"stated": {}, "named": {}}))
    for iso3, item, how, key, name in found:
        if key:
            names = held[iso3][item][how]
            names[key] = min(names.get(key) or name, name, key=len)
    out: dict[str, dict] = {}
    for iso3, cells in held.items():
        for item, here in cells.items():
            least = 2 if item in BROAD else 1  # one stray entry must not make a country a producer
            stated = len(here["stated"]) >= least
            names = here["stated"] if stated else here["named"] | here["stated"]
            if len(names) >= least:
                out.setdefault(iso3, {})[f"{item}/commercial_dp"] = {"medicines": len(names), "stated": stated, "examples": shown(names.values())}
    return out
