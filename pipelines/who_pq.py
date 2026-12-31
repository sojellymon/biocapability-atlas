"""WHO prequalification lists: which countries make prequalified vaccines, medicines and APIs.

The list pages name the maker but not the country. So one product page is opened per
maker and item, and the country is remembered in the snapshot: later runs only
open pages for makers not seen before. A maker with sites in several countries may
therefore be under-counted. Only the country is kept, never an address.

Medicine and API pages state the manufacturing sites, so they are official records.
Vaccine pages state the manufacturer's country, which is not quite the same thing, so
they are proxies. Where that is blank, the country of the responsible national regulator
stands in: WHO expects it to be where the vaccine is made, or finished and distributed.
"""
from __future__ import annotations

import html
import json
import re
import time
from collections import defaultdict
from collections.abc import Iterator

from common import REFRESHED, country_lookup, get_text, now, save_refreshed

BASE = "https://extranet.who.int"
LISTS = {
    "vaccine": "/prequal/vaccines/prequalified-vaccines",
    "api": "/prequal/medicines/prequalified/active-pharmaceutical-ingredients",
    "fpp": "/prequal/medicines/prequalified/finished-pharmaceutical-products",
}
SITES = {"api": "API Manufacturing Site(s)", "fpp": "FPP Manufacturing Site(s)"}
AXIS = {"vaccine": "commercial_dp", "api": "commercial_ds", "fpp": "commercial_dp"}
PEPTIDE = re.compile(r"oxytocin|carbetocin", re.I)
MRNA = re.compile(r"comirnaty|spikevax|mresvia|mnexspike", re.I)
STERILE = re.compile(r"inject|infusion", re.I)
PAUSE = 1.0


def text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<!--.*?-->", "", fragment, flags=re.S))).split())


def table(page: str) -> Iterator[tuple[dict[str, str], str]]:
    """Rows of the first table as (cells by heading, link to the product page)."""
    found = re.search(r"<table.*?</table>", page, re.S)
    rows = re.findall(r"<tr.*?</tr>", found.group(0), re.S) if found else []
    if not rows:
        return
    heads = [text(c).removesuffix("Sort descending").strip() for c in re.findall(r"<th.*?</th>", rows[0], re.S)]
    for row in rows[1:]:
        cells = [text(c) for c in re.findall(r"<td.*?</td>", row, re.S)]
        link = re.search(r'href="(/prequal/[^"?#]+)"', row)
        if link and len(cells) == len(heads):
            yield dict(zip(heads, cells)), link.group(1)


def item(kind: str, row: dict[str, str]) -> str | None:
    if kind == "vaccine":
        return None if MRNA.search(row["Commercial Name"]) else "vaccine"
    if kind == "api":
        return "peptide" if PEPTIDE.search(row["INN"]) else "sm_api"
    if row["Product Type"] != "Finished Pharmaceutical Product":
        return None  # biotherapeutics: the list does not say which modality
    if PEPTIDE.search(row["INN, Dosage Form and Strength"]):
        return "peptide"
    return "fillfinish" if STERILE.search(row["Dosage Form"]) else "sm_dp"


def countries_on(page: str, kind: str, lookup: dict[str, str]) -> list[str]:
    page = re.sub(r"<!--.*?-->", "", page, flags=re.S)
    if kind == "vaccine":
        names = re.findall(r'field-vwa-manufacturer-country .*?field__item">(.*?)</div>', page, re.S)
        if not names and "European Medicines Agency" not in text(page.partition("field-vwa-nra")[2][:600]):
            names = re.findall(r'field-vwa-nra-country .*?field__item">(.*?)</div>', page, re.S)
    else:
        parts = re.split(r'site-details[\w-]*container"><div>', page)
        names = [n for part in parts[1:] if text(part.split("</div>")[0]) == SITES[kind]
                 for n in re.findall(r'field-country-tx [^>]*>(.*?)</div>', part, re.S)]
    places = {text(n) for n in names}
    for unknown in sorted(n for n in places if n.lower() not in lookup):
        print("Unplaced country name:", unknown)
    return sorted({lookup[n.lower()] for n in places if n.lower() in lookup})


def listed(kind: str) -> Iterator[tuple[str, str, str]]:
    """(maker, item, product page) for every row of a list."""
    first = None
    for n in range(100):
        rows = list(table(get_text(f"{BASE}{LISTS[kind]}?page={n}")))
        time.sleep(PAUSE)
        if not rows or rows[0] == first:
            return
        first = rows[0]
        for row, link in rows:
            maker = row["Manufacturer" if kind == "vaccine" else "Applicant"]
            what = item(kind, row)
            if maker and what:
                yield maker, what, link


def main() -> None:
    path = REFRESHED / "who_pq.json"
    known = json.loads(path.read_text(encoding="utf-8"))["makers"] if path.exists() else {}
    lookup, makers = country_lookup(), {}
    for kind in LISTS:
        seen = 0
        for maker, what, link in listed(kind):
            seen += 1
            key = f"{kind}/{what}/{maker}"
            if makers.get(key):
                continue
            if known.get(key):
                makers[key] = known[key]
                continue
            makers[key] = countries_on(get_text(BASE + link), kind, lookup)
            time.sleep(PAUSE)
        if not seen:
            raise SystemExit(f"who_pq: the {kind} list came back empty; has the page changed?")
    blank = [k for k, v in makers.items() if not v]
    print(f"who_pq: {len(makers)} makers, {len(blank)} with no country stated")
    countries: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for key, places in makers.items():
        kind, what, _ = key.split("/", 2)
        for iso3 in places:
            countries[iso3][f"{kind}/{what}/{AXIS[kind]}"] += 1
    save_refreshed("who_pq.json", {
        "source_id": "who_pq", "data_as_of": now()[:10], "retrieved_at": now(), "makers": makers, "countries": countries,
    }, size=lambda cs: sum(sum(c.values()) for c in cs.values()))


if __name__ == "__main__":
    main()
