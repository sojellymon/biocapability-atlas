"""WHO prequalification product pages: which companies' sites make each product, and in which country.

The lists name an applicant, who is often not the maker. Each medicine and API page names the
manufacturing sites of the finished product and of its active ingredient, so every product page
is opened once. Later runs open pages for new products, plus the pages read longest ago.

Vaccine pages name the manufacturer but not where each step is done, so they are proxies.
Only the company name and country are kept, never an address.
"""
from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator

import who_pq
from common import REFRESHED, country_lookup, get_text, now, save_refreshed
from who_pq import BASE, LISTS, PAUSE, PEPTIDE, text

RECHECK = 60  # old pages reopened each month, so that every page is reread about once a year
STEPS = {"API Manufacturing Site(s)": "commercial_ds", "FPP Manufacturing Site(s)": "commercial_dp"}
FIELD = re.compile(r'field--name-field-(sit-org-name|country-tx) [^>]*>(.*?)</div>', re.S)


def sites(page: str, lookup: dict[str, str]) -> list[list[str]]:
    """[step, company, country] for each manufacturing site on a medicine or API page."""
    found = set()
    for part in re.split(r'site-details[\w-]*container"><div>', re.sub(r"<!--.*?-->", "", page, flags=re.S))[1:]:
        step, name = STEPS.get(text(part.split("</div>")[0])), None
        for field, value in FIELD.findall(part) if step else ():
            value = text(value)
            if field == "sit-org-name":
                name = value
            elif name and value:
                if value.lower() in lookup:
                    found.add((step, name, lookup[value.lower()]))
                else:
                    print("Unplaced country name:", value)
                name = None  # a site with no country must not borrow the next one's
    return sorted(map(list, found))


def products() -> Iterator[tuple[str, dict]]:
    """Product page and what the list says about it, for every row we can class."""
    for kind, address in LISTS.items():
        first = None
        for n in range(100):
            rows = list(who_pq.table(get_text(f"{BASE}{address}?page={n}")))
            time.sleep(PAUSE)
            if not rows or rows[0] == first:
                break
            first = rows[0]
            for row, link in rows:
                item = who_pq.item(kind, row)
                if not item:
                    continue
                if kind == "vaccine":
                    yield link, {"kind": kind, "maker": row["Manufacturer"], "product": row["Vaccine Type"], "items": {"commercial_dp": item}}
                    continue
                name = row["INN" if kind == "api" else "INN, Dosage Form and Strength"]
                items = {"commercial_ds": "peptide" if PEPTIDE.search(name) else "sm_api"}
                if kind == "fpp":
                    items["commercial_dp"] = item
                yield link, {"kind": kind, "product": name, "items": items}


def main() -> None:
    path = REFRESHED / "who_makers.json"
    known = json.loads(path.read_text(encoding="utf-8"))["products"] if path.exists() else {}
    lookup, today = country_lookup(), now()[:10]
    listed = dict(products())
    kinds = {p["kind"] for p in listed.values()}
    if kinds != set(LISTS):
        raise SystemExit(f"who_makers: lists that came back empty: {set(LISTS) - kinds}; has the page changed?")
    old = sorted((link for link in listed if link in known), key=lambda link: known[link]["read"])
    again = {link for link in old[:RECHECK] if known[link]["read"] < today}
    for link, p in listed.items():
        if link in known and link not in again:
            p |= {k: known[link][k] for k in ("read", "sites")}
            continue
        page = get_text(BASE + link)
        time.sleep(PAUSE)
        if p["kind"] == "vaccine":
            p["sites"] = [["commercial_dp", p["maker"], iso3] for iso3 in who_pq.countries_on(page, "vaccine", lookup)]
        else:
            p["sites"] = sites(page, lookup)
        p["read"] = today
    for p in listed.values():
        p.pop("maker", None)
    print(f"who_makers: {len(listed)} products, {sum(not p['sites'] for p in listed.values())} naming no site")
    countries: dict[str, set[str]] = {}
    for p in listed.values():
        for _, name, iso3 in p["sites"]:
            countries.setdefault(iso3, set()).add(name)
    save_refreshed("who_makers.json", {
        "source_id": "who_pq", "data_as_of": today, "retrieved_at": now(), "products": listed,
        "countries": {i: len(names) for i, names in countries.items()},
    }, size=lambda cs: sum(cs.values()))


if __name__ == "__main__":
    main()
