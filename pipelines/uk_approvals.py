"""MHRA: medicines granted a UK national licence since January 2014, with the therapeutic area inferred from the ingredient.

GOV.UK publishes the grants as PDF lists, two a month. They name the active ingredient but give no disease, class or
code. The area is inferred: an ingredient takes the ATC codes that Health Canada and EMA give it, and is placed only
in areas that all of those codes share. So the records are proxies.

Not covered: medicines licensed before 2014, medicines licensed through the EU, and products with several active
ingredients. A licence granted since may have been withdrawn; the lists do not say.

Run by hand each quarter. Needs pdftotext (poppler-utils), so it is not part of the monthly refresh.
"""
from __future__ import annotations

import re
import subprocess
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from datetime import datetime

import atc
import ema
from common import fetch, get_json, now, save_refreshed
from national_approvals import CANADA, FOLDER

LISTS = "/government/collections/marketing-authorisations-lists-of-granted-licences"
API = "https://www.gov.uk/api/content"
PAUSE = 0.5
ROW = re.compile(r"\s*((?:PL|PLGB|PLNI)\s*\d{4,5}\s*/\s*\d{4})\s+(\d\d/\d\d/\d{4})\s+(.*)")
# Words for the salt or water in a substance name.
SALT = re.compile(r"\b((di|tri|mono|hemi|sesqui|tetra|penta|hexa|hepta|di-?hydro)?(hydrate|hydrated|hydrochloride|hydrobromide|chloride|bromide|nitrate|sul(f|ph)ate|phosphate|sodium|potassium|calcium)"
                  r"|magnesium|zinc|hydrogen|mesil?ate|mesylate|besil?ate|besylate|tosil?ate|tosylate|maleate|malate|fumarate|tartrate|bitartrate|succinate|citrate|acetate|lactate|oxalate|edisil?ate"
                  r"|esil?ate|embonate|pamoate|medoxomil|cilexetil|etexilate|disoproxil|alafenamide|olamine|dimesylate|xinafoate|es[iy]late|palmitate|benzoate|hemipentahydrate|axetil|trometamol|tromethamine|lysine|arginine|erbumine|tert-butylamine|anhydrous|hydrous|micronised"
                  r"|acid|propionate|dipropionate|valerate|furoate|decanoate|enantate|as|equivalent|to|and)\b", re.I)


def key(substance: str) -> str:
    """A substance name without its salt, so that lists that word it differently meet. A name that is only a salt is kept whole."""
    text = " ".join(re.sub(r"\(.*?\)|[,;.*]", " ", substance).lower().split())
    return " ".join(SALT.sub(" ", text).split()) or text


def grants(text: str) -> Iterator[tuple[str, str, str]]:
    """Licence number, date granted and one active ingredient for each line of a list. A product has a line per ingredient."""
    for line in text.split("\n"):
        if m := ROW.match(line):
            cells = re.split(r"\s{2,}", m[3].strip())
            if len(cells) >= 4 and re.match(r"[\d.,<>]", cells[3]):  # holder, product, ingredient, quantity
                yield re.sub(r"\s+", "", m[1]), datetime.strptime(m[2], "%d/%m/%Y").date().isoformat(), cells[2]


def codes(pairs: Iterable[tuple[str, str]]) -> dict[str, set[str]]:
    out: dict[str, set[str]] = defaultdict(set)
    for code, name in pairs:
        if atc.FULL.fullmatch(code := code.strip().upper()) and name:
            out[key(name)].add(code)
    return out


def tally(rows: Iterable[tuple[str, str, str]], known: dict[str, set[str]]) -> dict:
    products: dict[str, set[str]] = defaultdict(set)
    granted: dict[str, str] = {}
    for number, day, substance in rows:
        products[number].add(key(substance))
        granted[number] = day
    single: Counter[str] = Counter()
    newest: dict[str, str] = {}
    for number, names in products.items():
        if len(names) == 1 and "no actives present" not in names:
            (name,) = names
            single[name] += 1
            newest[name] = max(newest.get(name, ""), granted[number])
    placed = {name: set.intersection(*(atc.areas(c) for c in known[name])) for name in single if known.get(name)}
    area: dict[str, list[str]] = defaultdict(list)
    for name in sorted(single, key=lambda n: (-single[n], n)):
        for a in placed.get(name, ()):
            area[a].append(name)
    return {"total": len(single), "matched": len(placed), "placed": sum(bool(x) for x in placed.values()), "area": {a: len(n) for a, n in area.items()},
            "newest": {a: max(newest[x] for x in n) for a, n in area.items()}, "examples": {a: n[:atc.EXAMPLES] for a, n in area.items()}}


def read(url: str) -> str:
    time.sleep(PAUSE)
    return subprocess.run(["pdftotext", "-layout", "-", "-"], input=fetch(url, "application/pdf"), capture_output=True, check=True).stdout.decode("utf-8", "replace")


def main() -> None:
    pages = [d["base_path"] for d in get_json(API + LISTS)["links"]["documents"]]
    files = [a["url"] for p in pages for a in get_json(API + p)["details"].get("attachments", []) if a["content_type"] == "application/pdf"]
    rows = []
    for url in files:
        found = list(grants(read(url)))
        if not found:
            raise SystemExit(f"uk_approvals: no licences read from {url}")
        rows += found
    canada = [(c["tc_atc_number"] or "", c["tc_atc"] or "") for c in get_json(f"{CANADA}therapeuticclass/?lang=en&type=json")]
    europe = [(m["atc_code_human"], m["international_non_proprietary_name_common_name"]) for m in get_json(ema.URL)["data"] if m["category"] == "Human"]
    save_refreshed(f"{FOLDER}/GBR.json", {
        "source_id": "mhra_grants", "regulator": "MHRA", "page": f"https://www.gov.uk{LISTS}", "inferred": True, "data_as_of": max(day for _, day, _ in rows), "retrieved_at": now(),
        "countries": {"GBR": tally(rows, codes(canada + europe))},
    }, size=lambda cs: sum(c["placed"] for c in cs.values()))


if __name__ == "__main__":
    main()
