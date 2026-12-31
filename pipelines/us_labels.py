"""DailyMed labels: which companies US medicine labels list as makers, and in which country.

A label lists each establishment and what it does, by DUNS number, but no country. FDA's
registrations file (DECRS) gives the country for the same number. An establishment that is
not in the file is left out, never guessed. Matching is on the number alone, and the number
is not published.

FDA refuses scripted downloads of DECRS, so this is run by hand after downloading the file:
    python pipelines/us_labels.py path/to/drls_reg.txt 2026-12-31 path/to/labels.jsonl
The last file is a cache of labels already read, kept outside the repository: it holds DUNS
numbers. A later run opens only new or revised labels. Neither file may be committed.

The label says who makes the medicine. The modality is inferred from its name, so every
record is a `proxy`.
"""
from __future__ import annotations

import csv
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

from common import fetch, get_json, now, rows, save_refreshed
from companies import tidy
from decrs import COUNTRY
from fda_labels import classify, since

BASE = "https://dailymed.nlm.nih.gov/dailymed/services/v2/spls"
TYPES = {"34391-3": "", "53404-0": "vaccine", "60683-0": "plasma", "60684-8": "cell"}
STEPS = {"API MANUFACTURE": "commercial_ds", "MANUFACTURE": "commercial_dp", "POSITRON EMISSION TOMOGRAPHY DRUG PRODUCTION": "commercial_dp"}
APPROVED = {"NDA", "ANDA", "BLA", "NDA AUTHORIZED GENERIC"}  # leaves out compounders, homeopathy and medical gas suppliers
WORKERS, PAUSE = 3, 0.5
RADIO = re.compile(
    r"\b(f|c|n|tc|ga|lu|i|in|tl|y|zr|cu|ra|rb|xe|sm|sr|cr|ac)[ -]?(18|11|13|99m|67|68|177|12[345]|131|111|201|90|89|64|223|82|133|153|51|225)\b|"
    r"technetium|fludeoxyglucose|flortaucipir|florbetapir|flutemetamol|iobenguane|thallous|dotatate|dotatoc", re.I)
GASES = re.compile(r"\b(oxygen|nitrogen|medical air|nitrous oxide|nitric oxide|helium|heliox|carbon dioxide|carbogen|0xygen|noxivent|ulspira)\b|\bair\b", re.I)  # mostly welding-gas suppliers
INJECTED = re.compile(r"^(INTRA(?!NASAL|VAGINAL|UTERINE|ORAL|CANAL)|SUBCUTANEOUS|EPIDURAL|INFILTRATION|PERINEURAL|PARENTERAL)")
# Firms that repack others' medicines. Their labels rarely list a maker, so they are not opened.
REPACKERS = re.compile(
    r"prepack|repack|a-s medication|proficient rx|nucare|physicians total|preferred pharm|aphena|pd-rx|direct ?_?rx|coupler|rpk pharm|redpharm|northwind|"
    r"rebel dist|aidarex|american health pack|unit dose serv|state of florida|asclemed|stat rx|healthfirst|carilion|blenheim|cardinal health|golden state med|"
    r"medical purchasing|major pharm|advanced rx|medsource|contract pharmacy|dispensing sol|mary.s medical|denton pharma|avkare|avpak|harkins|sportpharm|"
    r"vangard|quality care prod|lake erie|clinical solutions wh|henry schein|mckesson|keltman|liberty pharm|altura|southwood|readymeds|marlex|legacy pharm|"
    r"safecor|precision dose|medvantx|life line home|cambridge therap|new horizon rx", re.I)
N = "{urn:hl7-org:v3}"


def read(xml: bytes) -> dict:
    """What one label says: its medicines, and each establishment with a making step."""
    root = ET.fromstring(xml)
    medicines, codes = {}, {}
    for outer in root.iter(f"{N}manufacturedProduct"):
        inner = outer.find(f"{N}manufacturedProduct")
        if inner is None:
            continue
        generic = inner.findtext(f"{N}asEntityWithGeneric/{N}genericMedicine/{N}name") or inner.findtext(f"{N}name") or ""
        name = " ".join(generic.split()).lower()
        approval = {(c.get("displayName") or "").upper() for c in outer.findall(f"{N}subjectOf/{N}approval/{N}code")}
        if not name or not approval & APPROVED:
            continue
        routes = {(r.get("displayName") or "").upper() for r in outer.iter(f"{N}routeCode")}
        medicines[name] = medicines.get(name, False) or any(INJECTED.search(r) for r in routes)
        for c in inner.iter(f"{N}code"):
            if c.get("codeSystem") == "2.16.840.1.113883.6.69":
                codes[c.get("code")] = name
    makers = set()
    for author in root.findall(f"{N}author"):
        for entity in author.iter(f"{N}assignedEntity"):
            firm = entity.find(f"{N}assignedOrganization")
            ident = firm.find(f"{N}id") if firm is not None else None
            if ident is None:
                continue
            for act in entity.findall(f"{N}performance/{N}actDefinition"):
                step = STEPS.get((act.find(f"{N}code").get("displayName") or "").upper()) if act.find(f"{N}code") is not None else None
                if not step:
                    continue
                listed = {codes.get(c.get("code")) for c in act.iter(f"{N}code") if c.get("codeSystem") == "2.16.840.1.113883.6.69"}
                for name in (listed - {None}) or (() if listed else medicines):
                    makers.add((ident.get("extension") or "", " ".join((firm.findtext(f"{N}name") or "").split()), step, name))
    return {"medicines": medicines, "makers": sorted(makers)}


def wanted(start: str) -> Iterator[dict]:
    """Labels of the kinds we read, revised since `start`, from firms that do not only repack."""
    for code, kind in TYPES.items():
        page = 1
        while True:
            found = get_json(f"{BASE}.json?doctype={code}&pagesize=100&page={page}")
            for r in found["data"]:
                published = datetime.strptime(r["published_date"], "%b %d, %Y").strftime("%Y%m%d")
                if published >= start and not REPACKERS.search(r["title"].split("[")[-1]):
                    yield {"id": r["setid"], "version": r["spl_version"], "kind": kind}
            if page >= found["metadata"]["total_pages"]:
                break
            page += 1
            time.sleep(PAUSE)


def collect(labels: list[dict], cache: Path) -> dict[str, dict]:
    """Every wanted label, opening only those not in the cache at this version. Safe to stop and restart."""
    known = {}
    if cache.exists():
        for line in cache.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            known[r["id"], r["version"]] = r
    todo = [r for r in labels if (r["id"], r["version"]) not in known]
    print(f"us_labels: {len(labels)} labels, {len(todo)} to open", flush=True)

    def open_one(r: dict) -> dict:
        got = r | read(fetch(f"{BASE}/{r['id']}.xml", "*/*"))
        time.sleep(PAUSE)
        return got

    with cache.open("a", encoding="utf-8") as f, ThreadPoolExecutor(WORKERS) as pool:
        for r in pool.map(open_one, todo):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush()
            known[r["id"], r["version"]] = r
    return {r["id"]: known[r["id"], r["version"]] for r in labels}


def registered(lines: Iterable[str]) -> dict[str, str]:
    """Country of each registered establishment, by DUNS number. A number in two countries is dropped."""
    found: dict[str, set[str]] = {}
    for r in csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE):
        r = {k.strip(): v for k, v in r.items() if isinstance(k, str)}
        place = COUNTRY.search(r["ADDRESS"])
        if place and r["DUNS_NUMBER"].strip():
            found.setdefault(r["DUNS_NUMBER"].strip().zfill(9), set()).add(place[1])
    return {duns: next(iter(cs)) for duns, cs in found.items() if len(cs) == 1}


def items(name: str, step: str, kind: str, injected: bool) -> list[str]:
    """The modalities one medicine counts towards for one step."""
    if RADIO.search(name):
        return ["radio"]
    if GASES.search(name):
        return []
    if kind == "vaccine":
        special = "mrna" if "mrna" in name else "vaccine"
        return [special, "fillfinish"] if step == "commercial_dp" and injected else [special]
    # classify() drops broad groups with a single medicine, which suits phrases but not a listed maker, so a second name is added and ignored.
    pair = {name, "placeholder"}
    got = classify(step, pair, pair if injected else set(), {name} if kind == "plasma" else set())
    return [k for k, v in got.items() if name in v]


def tally(labels: dict[str, dict], places: dict[str, str], known: set[str]) -> tuple[dict, dict]:
    """Country, company, then "modality/step" with its medicines, each with the id of one label."""
    out: dict[str, dict] = {}
    seen, lost = set(), set()
    for r in labels.values():
        for duns, company, step, name in r["makers"]:
            iso3 = places.get(duns.zfill(9))
            (seen if iso3 in known else lost).add(duns)
            company = tidy(company)  # drops town names, plant names and addresses
            if iso3 not in known or not re.search(r"[^\W\d_]{2}", company):  # some labels give a number for a name
                continue
            for item in items(name, step, r["kind"], r["medicines"].get(name, False)):
                out.setdefault(iso3, {}).setdefault(company, {}).setdefault(f"{item}/{step}", {}).setdefault(name, r["id"])
    return out, {"matched": len(seen), "unmatched": len(lost)}


def main(path: str, as_of: str, cache: str) -> None:
    date.fromisoformat(as_of)
    with open(path, encoding="latin-1", newline="") as f:
        places = registered(f)
    start = since(date.today())
    labels = collect(list({r["id"]: r for r in wanted(start)}.values()), Path(cache))
    countries, matched = tally(labels, places, {r["iso3"] for r in rows("countries.csv")})
    print(f"us_labels: establishments {matched}; labels naming a maker {sum(bool(r['makers']) for r in labels.values())}")
    save_refreshed("us_labels.json", {
        "source_id": "dailymed", "data_as_of": now()[:10], "registrations_as_of": as_of, "from": start, "retrieved_at": now(),
        "labels": len(labels), "establishments": matched, "countries": countries,
    }, size=lambda cs: sum(map(len, cs.values())))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("Usage: python pipelines/us_labels.py path/to/drls_reg.txt YYYY-MM-DD path/to/labels.jsonl")
    main(*sys.argv[1:])
