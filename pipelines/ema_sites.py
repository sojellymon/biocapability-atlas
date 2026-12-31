"""EMA product information: the countries where the active substances of authorised biologics are made.

Annex II of every biological medicine names each manufacturer of the active substance and
its address. Only the company name and country are kept. Sites that only release batches are ignored.
Medicines without a biological active substance have no such list, so small molecules,
oligonucleotides and radiopharmaceuticals are not covered.

Run by hand each quarter, because the documents are PDFs and Python's standard library
cannot read them. It needs `pdftotext` (from poppler). Only documents revised since the last
run are downloaded; a first run takes about half an hour:

    python pipelines/ema_sites.py
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
import time
import urllib.error
from collections import defaultdict
from pathlib import Path

from common import REFRESHED, country_lookup, fetch, get_json, now, save_refreshed
from ema import URL

DOCUMENT = "https://www.ema.europa.eu/en/documents/product-information/{}-epar-product-information_en.pdf"
PAUSE = 2.0  # EMA answers 429 to a faster pace
# Modality from the substance name and the ATC code. First match wins, apart from the pairs in ALSO.
RULES = [
    ("mrna", r"\bmrna\b|messenger rna|meran\b", None),
    ("vector", r"parvovec|laherparepvec|firadenovec|geperpavec|adenovirus", None),
    ("cell_allo", r"tabelecleucel|darvadstrocel|allogene?ic|omidubicel", None),
    ("cell_auto", r"leucel\b|temcel\b|autologous", None),
    ("vaccine", r"\bvaccine\b", r"J07"),
    ("adc", r"vedotin|deruxtecan|govitecan|emtansine|ravtansine|soravtansine|tesirine|ozogamicin|mafodotin", None),
    ("protein_micro", r"certolizumab|ranibizumab|brolucizumab|caplacizumab|\binsulin|grastim\b|somatropin|interferon (alfa|beta-1b)|anakinra|"
                      r"romiplostim|metreleptin|aspar?ag\w*ase|crisantaspase|rasburicase|glucarpidase|imlifidase|pegvaliase|pegzilarginase", None),
    ("mab_mamm", r"(mab|bart|tug|mig|cept)\b|dulaglutide|\bepoetin|darbepoetin|(folli|lu|thyro|gonado)tropin|\w+cog (alfa|beta|gamma|delta|pegol)|"
                 r"ase (alfa|beta)\b|interferon beta-1a|\w+teplase|galsulfase|idursulfase|imiglucerase|laronidase|efgartigimod|dibotermin", None),
    ("peptide", r"glutide\b|tirzepatide|teriparatide|glucagon", None),
    ("plasma", r"human (normal|hepatitis|plasma|coagulation|fibrinogen|protein|thrombin|albumin|von willebrand)|(inhibitor|globulin)\s\(human\)", r"J06B[AB]"),
]
# Eptinezumab is made in yeast in one country and mammalian cells in another; sebelipase alfa comes from hen eggs.
SKIP = r"eptinezumab|sebelipase"
ALSO = {"vector": ("gene",)}  # an authorised viral vector is itself the in vivo gene therapy
HEADING = r"Names?\s+and\s+address(?:es)?\s+of\s+the\s+manufacturers?(?:\(s\))?\s+"
MAKERS = re.compile(HEADING + r"of\s+the\s+biological(?:ly)?\s+active\s+substances?(?:\(s\))?(.*?)"
                    r"(?=" + HEADING + r"responsible|B\.\s+CONDITIONS)", re.S | re.I)
SPELLINGS = {"usa": "USA", "u.s.a": "USA", "us": "USA", "united states of america (usa)": "USA", "uk": "GBR", "great britain": "GBR", "korea": "KOR",
             "south korea": "KOR", "republic of singapore": "SGP", "republic of ireland": "IRL", "p.r. china": "CHN", "pr china": "CHN", "northern ireland": "GBR",
             "korea republic of": "KOR", "taiwan r o c": "TWN", "india ind": "IND"}
# Lines between addresses: joining words, a manufacturing step, or a country printed twice.
NOT_A_NAME = re.compile(r"and|or|fermentation|granule recovery|drug substance manufacture|(singapore|usa|puerto rico)[\s\d]*", re.I)
# A US state, the tail of New Jersey, towns in several US states, and the tail of New Mexico.
AMBIGUOUS = {"georgia", "jersey", "lebanon", "mexico"}


def modalities(substance: str, atc: str) -> list[str]:
    if re.search(SKIP, substance, re.I):
        return []
    for item, words, code in RULES:
        if (words and re.search(words, substance, re.I)) or (code and re.match(code, atc)):
            if item == "vector" and atc.startswith("J07"):
                return ["vaccine", "vector"]
            return [item, *ALSO.get(item, ())]
    return []


def country_at_end(line: str, lookup: dict[str, str]) -> str | None:
    """The country a line of an address ends with, ignoring a postcode after it."""
    words = re.sub(r"[.,;:()]", " ", line.lower().replace("u.s.a", "usa").replace("u.s", "us")).split()
    while words and any(c.isdigit() for c in words[-1]):
        words.pop()
    for size in range(min(5, len(words)), 0, -1):
        name = " ".join(words[-size:])
        if name in lookup and name not in AMBIGUOUS:
            return lookup[name]
    return None


def countries_in(text: str, lookup: dict[str, str]) -> tuple[set[str], int]:
    """Countries that end an address in the list of active substance makers, and how many addresses had none."""
    found, unplaced = set(), 0
    for section in MAKERS.findall(text):
        for block in re.split(r"\n\s*\n", section):
            lines = [" ".join(line.split()) for line in block.splitlines()]
            lines = [line for line in lines if len(line) > 1 and not line.isdigit()]
            here, last = set(), None
            for i, line in enumerate(lines):
                # A long country name can wrap onto the next line.
                place = country_at_end(line, lookup) or (country_at_end(f"{lines[i - 1]} {line}", lookup) if i else None)
                if place == "USA" and last == "PRI":
                    place = None  # "Puerto Rico" then "USA" is one address
                if place:
                    here.add(place)
                last = place
            found |= here
            unplaced += len(lines) > 2 and not here
    return found, unplaced


def makers_in(section: str, lookup: dict[str, str]) -> list[list[str]]:
    """[company, country] for each address in the list of active substance makers: the first line, and the country that ends it."""
    lines = [" ".join(line.split()) for line in section.splitlines()]
    lines = [line for line in lines if not line.isdigit()]
    found, name, last, before = set(), None, None, ""
    for i, line in enumerate(lines):
        if len(line) < 2:
            continue
        place = country_at_end(line, lookup) or (country_at_end(f"{before} {line}", lookup) if name and before else None)
        before = line
        following = lines[i + 1] if i + 1 < len(lines) else ""
        if place and following[:1].isdigit() and not any(c.isdigit() for c in line):
            place = None  # a department named after its country, with the street still to come
        if name is None:
            alone = not following
            if place and "," in line and not alone or place and line.count(",") > 1:
                found.add((line.split(",")[0], place))  # the whole address on one line
                last = place
            elif not alone and not line.endswith(":") and not NOT_A_NAME.fullmatch(line):
                name = line
        elif place:
            found.add((name, place))
            name, last = None, place
        elif re.fullmatch(r"and|or", line, re.I):
            name = None
    # Two columns read as one line.
    return sorted([re.sub(r"^(.+) \1$", r"\1", n), p] for n, p in found)


def read(slug: str) -> str | None:
    time.sleep(PAUSE)
    try:
        pdf = fetch(DOCUMENT.format(slug), "application/pdf")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(pdf)
        f.flush()
        return subprocess.run(["pdftotext", "-layout", f.name, "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def main() -> None:
    path = REFRESHED / "ema_sites.json"
    known = json.loads(path.read_text(encoding="utf-8"))["medicines"] if path.exists() else {}
    lookup = country_lookup() | SPELLINGS
    report, medicines, missing, unplaced, unnamed, todo = get_json(URL), {}, [], [], [], {}
    for m in report["data"]:
        if m["category"] != "Human" or m["medicine_status"] != "Authorised":
            continue
        items = modalities(f"{m['international_non_proprietary_name_common_name']} {m['active_substance']}", m["atc_code_human"] or "")
        if not items:
            continue
        slug = m["medicine_url"].rpartition("/")[2]
        old = known.get(slug)
        if old and old["revision"] == m["revision_number"]:
            medicines[slug] = old | {"items": items}
        else:
            todo[slug] = {"revision": m["revision_number"], "items": items}
    for slug, m in todo.items():
        text = read(slug)
        if text is None:
            missing.append(slug)
            continue
        places, blank = countries_in(text, lookup)
        if blank or not places:
            unplaced.append(f"{slug} ({blank})")
        makers = {tuple(m) for section in MAKERS.findall(text) for m in makers_in(section, lookup)}
        medicines[slug] = m | {"countries": sorted(places), "makers": sorted(map(list, makers))}
        if {iso3 for _, iso3 in makers} != places:
            unnamed.append(slug)
    print(f"ema_sites: {len(medicines)} medicines; no document: {missing}; address without a country: {unplaced}; country without a named maker: {unnamed}")
    countries: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for slug, m in medicines.items():
        for iso3 in m["countries"]:
            for item in m["items"]:
                countries[iso3][item].append(slug)
    save_refreshed("ema_sites.json", {
        "source_id": "ema_sites", "data_as_of": report["meta"]["timestamp"][:10], "retrieved_at": now(), "medicines": medicines,
        "countries": {i: {k: len(v) for k, v in c.items()} for i, c in countries.items()},
    }, size=lambda cs: sum(sum(c.values()) for c in cs.values()))


if __name__ == "__main__":
    main()
