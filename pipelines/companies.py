"""Company names in official records: one display name per company, and who makes what in each country.

Sources print the same firm many ways ("Lonza AG", "Lonza Biologics Tuas Pte. Ltd."). Names are
joined only when they differ in spelling, punctuation or legal form, or when
`data/curated/company_names.csv` says that names starting a certain way are one company. A blank
company in that file leaves the name out. Never join on a shared first word: Merck KGaA and
Merck Sharp & Dohme are unrelated.

A record names a maker. It does not show that the plant is running, how much it makes or who owns it.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from datetime import date

from anvisa_gmp import FOLDER
from ema_sites import DOCUMENT
from who_pq import BASE

LEGAL = (r"limited liability company|unlimited company|designated activity company|joint[- ]stock company|public limited company|"
         r"co\.?,? ?ltd|company|ltda|limitada|eireli|epp|corporation|corp|limited|ltd|incorporated|inc|llc|l\.l\.c|lp|plc|gmbh|kgaa|kg|ag|se|dac|uc|ulc|"
         r"private|pvt|pte|pty|sdn\.? ?bhd|bhd|s\.? ?p\.? ?a|s\.? ?r\.? ?l|s\.? ?a\.? ?r\.? ?l|s\.? ?à\.? ?r\.? ?l|s\.? ?a\.? ?s|s\.? ?a\.? ?u|"
         r"s\.? ?l\.? ?u|s\.? ?l|s\.? ?a|n\.? ?v|b\.? ?v|a/s|as|ab|oy|kft|d\.? ?o\.? ?o|hf|ehf|zrt|jsc|co|tbk|persero|m/s|uab|pt|l\.? ?p|s/a|a\.? ?s|fze|s\.? ?a\.? de c\.? ?v|aps|sas|srl|spa")
TAIL = re.compile(rf"[\s,.&(]+(?:{LEGAL})[.)]*$", re.I)
# What follows the legal form is a unit, plant, town or trading name: "Cipla Limited Goa", "Gland Pharma Limited-Dundigal".
REST = re.compile(r"(?<=[\w)]{3})((?:\s+co)?[\s,.]+(?:limited|ltd|inc|incorporated|llc|gmbh(?:\s*&\s*co\.?,?\s*kg)?|corporation))\b(?!\s*[&(]).*$", re.I)
HEAD = re.compile(r"^(?:m/s|pt|uab|jsc|as|nv|n\.v)\b\.?\s+|^joint[- ]stock company\s+", re.I)
NOT_THE_MAKER = re.compile(r"\((?:diluent|suspended|intermediate)", re.I)  # WHO's own remarks beside a site
EXAMPLES = 3
LABEL = "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid="


def fold(name: str) -> str:
    """Lower case, no accents or punctuation, for comparing names."""
    plain = unicodedata.normalize("NFKD", name.replace("ı", "i")).encode("ascii", "ignore").decode().lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", plain).split())


def tidy(name: str) -> str:
    """The name without notes in brackets, a trailing address, or its legal form."""
    name = re.split(r"\s+\((?!p\)|pvt|pty|india|israel|china|australia|shenzhen|mumbai)|\s+t/a\s", " ".join(name.split()), flags=re.I)[0]
    name = re.split(r",\s+(?=[^,]*\d)", name)[0]
    name = REST.sub(r"\1", name)
    short = HEAD.sub("", name).strip(" ,.")
    while (cut := TAIL.sub("", short).strip(" ,.&-")) != short and cut:
        short = cut
    return short


def spoken(name: str) -> str:
    """A name printed all in capitals, in ordinary letters. Short words may be initials, so they stay."""
    return re.sub(r"[^\W\d_]{4,}", lambda m: m[0].capitalize(), re.sub(r"(?<= )(AND|OF|DE|DA|DO|DAS|DOS|DEL|E|Y|ET|UND)(?= )", lambda m: m[0].lower(), name)) if name.isupper() else name


class Names:
    def __init__(self, table: Iterable[dict[str, str]]):
        self.starts = sorted(((fold(r["starts_with"]), r["company"].strip()) for r in table), key=lambda x: -len(x[0]))

    def company(self, name: str) -> str | None:
        """The display name, or None if the name is to be left out. The longest matching start wins."""
        keys = {fold(name) + " ", fold(tidy(name)) + " "}
        for start, company in self.starts:
            if any(key.startswith(start + " ") for key in keys):
                return company or None
        return spoken(tidy(name))


def ema_records(snap: dict) -> Iterator[tuple]:
    for slug, m in snap["medicines"].items():
        for name, iso3 in m.get("makers", ()):
            for item in m["items"]:
                yield iso3, name, item, "commercial_ds", "official", snap["source_id"], (slug.replace("-", " ").capitalize(), DOCUMENT.format(slug))


def who_records(snap: dict) -> Iterator[tuple]:
    for link, p in snap["products"].items():
        for step, name, iso3 in p["sites"]:
            if NOT_THE_MAKER.search(name):
                continue
            product = re.split(r"\s+(?:tablet|capsule|solution|suspension|powder|granules|concentrate|lyophili[sz]ed)", p["product"], flags=re.I)[0]
            yield iso3, name, p["items"][step], step, "proxy" if p["kind"] == "vaccine" else "official", snap["source_id"], (product.strip(" ,"), BASE + link)


def stated_capacity(table: Iterable[dict[str, str]], tax: dict, known: set[str], sources: dict[str, dict]) -> dict[str, list[dict]]:
    """Capacity by country, only as the company put it. Nothing here reads, adds up or compares the numbers."""
    out: dict[str, list[dict]] = defaultdict(list)
    for r in table:
        problem = ("unknown country" if r["iso3"] not in known else "unknown modality or stage" if r["item"] not in tax["modalities"] or r["axis"] not in tax["modality_axes"]
                   else "source not live" if sources.get(r["source_id"], {}).get("status") != "live" else "quote needs a number" if not re.search(r"\d", r["quote"])
                   else "record_url must be an https link" if not r["record_url"].startswith("https://") else "record_date must be YYYY-MM-DD" if not re.fullmatch(r"\d{4}-\d\d-\d\d", r["record_date"])
                   else "company is missing" if not r["company"].strip() else "")
        if problem:
            raise SystemExit(f"capacity.csv, {r['company'] or 'unnamed'}, {r['iso3']}: {problem}")
        out[r["iso3"]].append({k: r[k] for k in ("company", "item", "axis", "quote", "source_id", "record_url", "record_date")})
    return {iso3: sorted(found, key=lambda r: (fold(r["company"]), r["item"], r["axis"])) for iso3, found in out.items()}


def licensed_records(table: Iterable[dict[str, str]], tax: dict, known: set[str], sources: dict[str, dict]) -> Iterator[tuple]:
    """Companies on a national regulator's list of licensed manufacturers, copied by hand from a document."""
    for r in table:
        problem = ("unknown country" if r["iso3"] not in known else "unknown modality or stage" if r["item"] not in tax["modalities"] or r["axis"] not in tax["modality_axes"]
                   else "source not live" if sources.get(r["source_id"], {}).get("status") != "live" else "record_url must be an https link" if not r["record_url"].startswith("https://")
                   else "dates must be YYYY-MM-DD" if not all(re.fullmatch(r"\d{4}-\d\d-\d\d", r[k]) for k in ("record_date", "valid_to")) else "company or covers is missing" if not (r["company"].strip() and r["covers"].strip()) else "")
        if problem:
            raise SystemExit(f"licensed_makers.csv, {r['company'] or 'unnamed'}, {r['iso3']}: {problem}")
        day = date.fromisoformat(r["valid_to"])
        yield r["iso3"], r["company"], r["item"], r["axis"], "official", r["source_id"], (f"Licence for {r['covers']}, valid to {day.day} {day:%b %Y}", r["record_url"])


def hand_records(table: Iterable[dict[str, str]], tax: dict, known: set[str], sources: dict[str, dict]) -> Iterator[tuple]:
    """Makers named in a single record found by hand: a paper, a regulator's page, a company's own report."""
    for r in table:
        problem = ("unknown country" if r["iso3"] not in known else "unknown modality or stage" if r["item"] not in tax["modalities"] or r["axis"] not in tax["modality_axes"]
                   else "unknown evidence class" if r["evidence_class"] not in tax["shelf_life_months"] else "source not live" if sources.get(r["source_id"], {}).get("status") != "live"
                   else "record_url must be an https link" if not r["record_url"].startswith("https://") else "record_date must be YYYY-MM-DD, or blank for undated indirect evidence" if not re.fullmatch(r"\d{4}-\d\d-\d\d", r["record_date"]) and (r["record_date"] or r["evidence_class"] != "proxy")
                   else "company or covers is missing" if not (r["company"].strip() and r["covers"].strip()) else "")
        if problem:
            raise SystemExit(f"makers.csv, {r['company'] or 'unnamed'}, {r['iso3']}: {problem}")
        yield r["iso3"], r["company"], r["item"], r["axis"], r["evidence_class"], r["source_id"], (r["covers"], r["record_url"])


def us_records(snap: dict) -> Iterator[tuple]:
    for iso3, firms in snap["countries"].items():
        for name, makes in firms.items():
            for cell, medicines in makes.items():
                item, step = cell.split("/")
                for medicine, label in medicines.items():
                    yield iso3, name, item, step, "proxy", snap["source_id"], (medicine.capitalize(), LABEL + label)


def register_records(snap: dict, page: str) -> Iterator[tuple]:
    """Makers a national medicine register names. Where it states the production step for some medicines, only those count."""
    for iso3, firms in snap.get("makers", {}).items():
        for name, cells in firms.items():
            for cell, found in cells.items():
                item, step = cell.split("/")
                for medicine in found.get("stated") or found["named"]:
                    yield iso3, name, item, step, "official" if "stated" in found else "proxy", snap["source_id"], (medicine.capitalize(), page)


def anvisa_records(snap: dict) -> Iterator[tuple]:
    for name, iso3, item, step, number, until in snap["certificates"]:
        day = date.fromisoformat(until)
        yield iso3, name, item, step, "official", snap["source_id"], (f"GMP certificate {number}, valid to {day.day} {day:%b %Y}", FOLDER)


def spellings(firms: Iterable[str], names: Names) -> dict[str, str]:
    """The name to show for each printed one. Names that do not read as a company are left out.

    Where records spell one company several ways, the commonest spelling wins; on a tie, the one with fewer capitals."""
    spelt: dict[str, Counter] = defaultdict(Counter)
    keys = {}
    for name in firms:
        company = names.company(name) or ""
        if re.search(r"[^\W\d_]{2}", company):
            keys[name] = fold(company).replace("pharmaceuticals", "pharmaceutical").replace("solutions", "solution")
            spelt[keys[name]][company] += 1
    shown = {k: min(c, key=lambda s: (-c[s], sum(x.isupper() for x in s), s)) for k, c in spelt.items()}
    return {name: shown[key] for name, key in keys.items()}


def by_country(records: Iterable[tuple], shown: dict[str, str]) -> dict[str, list[dict]]:
    """Companies per country, in alphabetical order, each with what records say it makes."""
    held: dict[tuple, dict[tuple, dict]] = defaultdict(lambda: defaultdict(dict))
    for iso3, name, item, step, cls, source, product in records:
        if name in shown:
            held[iso3, shown[name]][item, step, cls, source].setdefault(*product)
    out: dict[str, list[dict]] = defaultdict(list)
    for (iso3, company), makes in sorted(held.items(), key=lambda kv: (kv[0][0], fold(kv[0][1]))):
        out[iso3].append({"name": company, "makes": [
            {"item": item, "axis": step, "evidence_class": cls, "source_id": source, "products": len(found), "examples": [[p, found[p]] for p in sorted(found, key=lambda p: (len(p), p))[:EXAMPLES]]}
            for (item, step, cls, source), found in sorted(makes.items())]})
    return dict(out)
