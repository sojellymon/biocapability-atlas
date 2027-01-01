"""Therapeutic areas from ATC codes, for regulators that give a code but not a disease.

ATC is WHO's classification of medicines. A code starts with the body system or type of treatment, and
its seven characters name one active ingredient or fixed combination. Only groups that point to one of
our areas are listed. Broad groups, such as painkillers, steroids or most older chemotherapy, are left
unplaced rather than guessed. The longest matching prefix wins, and an empty value means "not placed".

Cancer codes were renumbered in 2021 and 2022, so the old codes some registers still use are listed too.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable

EXAMPLES = 3
FULL = re.compile(r"[A-Z]\d\d[A-Z]{2}\d\d")

GROUPS = {
    "haem_onc": "L01AA02 L01AA09 L01BB L01BC01 L01BC07 L01BC08 L01EA L01EJ L01EL L01EM01 L01EX10 L01EX13 L01FA L01FB L01FC L01XF01 L01XG L01XH L01XL03 L01XL04 L01XL05 "
                "L01XL06 L01XL07 L01XL08 L01XX02 L01XX52 L04AX02 L04AX04 L04AX06 "
                "L01XC02 L01XC10 L01XC15 L01XC24 L01XE01 L01XE06 L01XE08 L01XE14 L01XE18 L01XE24 L01XE27 L01XX32",
    "solid_onc": "L01AX03 L01BA04 L01BC02 L01BC03 L01BC05 L01BC06 L01BC53 L01BC59 L01CD L01CE L01EB L01EC L01ED L01EE L01EF L01EH L01EK L01EN L01EX01 L01EX02 L01EX03 "
                 "L01EX05 L01EX07 L01EX08 L01FD L01FE L01FF L01FG L01XA L01XJ L01XK L02AE L02B "
                 "L01XC03 L01XC06 L01XC07 L01XC08 L01XC11 L01XC13 L01XC14 L01XC17 L01XC18 L01XC28 L01XC31 L01XC32 L01XC33 L01XE02 L01XE03 L01XE04 L01XE05 L01XE07 "
                 "L01XE11 L01XE13 L01XE15 L01XE16 L01XE17 L01XE23 L01XE25 L01XE26 L01XE28 L01XE29 L01XE33 L01XE35 L01XE36",
    "infect": "A02BD A07AA D01 D06BB G01 J01 J02 J04 J05 J06BC J06BD J07 P01 P02",
    "cardio": "B01A C01 C02 C03A C03B C03C C03D C03E C04 C07 C08 C09",
    "metabolic": "A08 A10 C10 H01AX01 H01CB H02CA H03 M04",
    "neuro": "L03AB07 L03AB08 L03AB13 L03AX13 L04AA23 L04AA27 L04AA31 L04AA36 L04AE01 L04AE02 L04AE03 L04AE04 L04AG03 L04AG08 L04AG12 L04AG14 L04AK02 L04AX07 L04AX09 "
             "M09AX07 N02BF N02C N03 N04 N06D N07A N07X",
    "mental": "N05A N05B N06A N06BA N07B",
    "resp": "L01EX09 L01XE31 L04AX05 R03 R07AA R07AB",
    "immuno": "A07EC A07EA D05 D11AH L04AB L04AC L04AF L04AX01 M01C R01AC R06 V01",
    "rare": "A16A B02BD B02BX06 B06AC L04AA25 L04AJ01 L04AJ02 L04AJ03 M09AX N07XX02 N07XX08 N07XX12 N07XX15 N07XX18 R07AX02 R07AX30 R07AX31 R07AX32 V03AC",
    "ophth": "S01",
    "renal": "B03XA B05D B05Z H05BX V03AE02 V03AE03 V03AE04 V03AE05 V03AE06 V03AE07 V03AE08",
    "maternal": "G02A G02CA H01BB J06BB01 R07AA",
    "gastro": "A02 A03A A03F A05 A06 A07B A07D A07E A07X C05A",
}
# Inside a listed group, but for something else.
NOT_PLACED = "A16AA01 A16AX01 B01AD12 B01AD13 B01AX01 B03XA06 C01CA C02AC02 L04AC02 L04AC03 L04AC08 L04AC11 M09AX01 N07XA"


def _table() -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for area, prefixes in GROUPS.items():
        for p in prefixes.split():
            out[p].add(area)
    for p in NOT_PLACED.split():
        out[p] = set()
    return dict(out)


TABLE = _table()


def areas(code: str) -> set[str]:
    """Areas of one ATC code. Each area is settled on its own, so a narrower entry for one area does not undo a wider one for another."""
    if any(code.startswith(p) for p in NOT_PLACED.split()):
        return set()
    return {area for p, found in TABLE.items() if code.startswith(p) for area in found}


def tally(products: Iterable[tuple[str, str]]) -> dict:
    """Count each full code once, from pairs of code and medicine name. A code is one active ingredient or fixed combination, however many products carry it.

    The examples are the medicines with the most products, so they are the ones a reader can most easily look up.
    """
    seen: dict[str, Counter] = defaultdict(Counter)
    for code, name in products:
        if FULL.fullmatch(code := code.strip().upper()):
            seen[code][" ".join(name.split()).lower()] += 1
    area: dict[str, list[str]] = defaultdict(list)
    for code in sorted(seen, key=lambda c: (-seen[c].total(), c)):
        for a in areas(code):
            area[a].append(seen[code].most_common(1)[0][0])
    return {"total": len(seen), "placed": sum(bool(areas(c)) for c in seen), "area": {a: len(names) for a, names in area.items()},
            "examples": {a: list(dict.fromkeys(n for n in names if n and not re.search("combina|prepara[tc]|inhibidores", n)))[:EXAMPLES] for a, names in area.items()}}
