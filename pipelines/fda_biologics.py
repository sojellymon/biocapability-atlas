"""FDA's biologics centre (CBER): licensed vaccines, and approved cell and gene therapies.

Drugs@FDA holds neither, so this reads the two lists on FDA's website. FDA says its site
is in the public domain. Its robots.txt asks for 30 seconds between requests, which is kept.

The vaccine list gives names only. Every vaccine counts under infectious disease, and the
list keeps some that are no longer sold. The cell and gene list gives no use either, so
the use comes from the product's label in openFDA or, where there is none, from its page
on FDA's site. Uses read from a page are kept in the snapshot, so a refresh opens only new
pages. To read one again, delete its entry there.
"""
from __future__ import annotations

import html
import json
import re
import time
from collections.abc import Callable
from urllib.parse import urljoin

from common import REFRESHED, get_text, matcher, now, save_refreshed, taxonomy
from fda_approvals import EXAMPLES, indications
from fda_labels import ask

SITE = "https://www.fda.gov/vaccines-blood-biologics/"
VACCINES = SITE + "vaccines/vaccines-licensed-use-united-states"
THERAPIES = SITE + "cellular-gene-therapy-products/approved-cellular-and-gene-therapy-products"
CRAWL_DELAY = 30
# Inherited diseases these therapies treat that the shared "rare" rule does not know. Kept here so that trial counts do not move.
ALSO_RARE = re.compile(r"leukodystrophy|aromatic l-amino acid|leukocyte adhesion deficiency|wiskott|epidermolysis bullosa|congenital athymia", re.I)
VECTOR = re.compile(r"herpes[- ]simplex virus[^.;]{0,30}vector", re.I)  # what the therapy is made from, not what it treats


def plain(markup: str) -> str:
    markup = re.sub(r"<(script|style)\b.*?</\1>", " ", markup, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", markup))).strip()


def listing(page: str, heading: str) -> tuple[str, list[dict]]:
    """The list's own date, and its rows with their links. Stops if the page has changed shape."""
    dated = re.search(r'current as of:.*?datetime="(\d{4}-\d{2}-\d{2})', page, re.S | re.I)
    table = re.search(r"<table.*?</table>", page, re.S)
    rows = [re.findall(r"<t[dh]\b.*?</t[dh]>", r, re.S) for r in re.findall(r"<tr.*?</tr>", table[0], re.S)] if table else []
    if not dated or not rows or not plain(rows[0][0]).startswith(heading):
        raise SystemExit(f"fda_biologics: the page headed {heading!r} has changed shape; keeping the previous snapshot")
    return dated[1], [{"name": plain(r[0]), "link": (re.search(r'href="([^"]+)"', r[0]) or ["", ""])[1]} for r in rows[1:] if r and plain(r[0])]


def brand(name: str) -> str:
    """The trade name. Cord blood banks share the name HPC, so those have none."""
    first = re.split(r"\s*\(|,", name)[0].strip(" ™®")
    return "" if first == "HPC" else first


def page_use(page: str) -> str:
    """The indication on a product page."""
    found = re.search(r"\bIndications?\b( and Usage)?:?(.*?)(?=\bProduct Information\b|\bSupporting Documents?\b|\bRelated Information\b|$)", plain(re.sub(r"<head.*?</head>", "", page, flags=re.S)))
    return found[2].strip()[:3000] if found else ""


def look_up(product: dict, kept: dict | None) -> dict:
    """The use on the current label, otherwise the one kept from FDA's page, otherwise the page itself."""
    name = brand(product["name"])
    labels = ask(f'openfda.brand_name.exact:("{name}" OR "{name.upper()}" OR "{name.title()}")', limit=1)["results"] if name else []
    if labels and (use := indications(labels[0]).strip()):
        return {"from": "label", "use": use[:3000]}
    if kept and kept["from"] == "page" and kept["use"]:
        return kept
    if not product["link"]:
        return {"from": "page", "use": ""}
    time.sleep(CRAWL_DELAY)
    use = page_use(get_text(urljoin(THERAPIES, product["link"])))
    return {"from": "page", "use": indications({"openfda": {"brand_name": [name] if name else []}, "indications_and_usage": [use]}).strip()}


def therapies(products: list[dict], known: dict[str, dict], find: Callable[[dict, dict | None], dict] = look_up) -> tuple[dict, dict]:
    """Counts by area, and the use found for each product."""
    areas = matcher(taxonomy()["areas"])
    uses = {p["name"]: find(p, known.get(p["name"])) for p in products}
    area, examples, placed = {}, {}, 0
    for name, found in uses.items():
        use = VECTOR.sub(" ", found["use"])
        matched = [k for k, rx in areas.items() if rx.search(use) or (k == "rare" and ALSO_RARE.search(use))]
        placed += bool(matched)
        for k in matched:
            area[k] = area.get(k, 0) + 1
            examples.setdefault(k, []).append(brand(name) or "cord blood products")
    return {"total": len(uses), "placed": placed, "area": area, "examples": {k: list(dict.fromkeys(v))[:EXAMPLES] for k, v in examples.items()}}, uses


def main() -> None:
    as_of, vaccines = listing(get_text(VACCINES), "Product Name")
    save_refreshed("fda_vaccines.json", {
        "source_id": "fda_vaccines", "data_as_of": as_of, "retrieved_at": now(),
        "countries": {"USA": {"total": len(vaccines)}} if vaccines else {},
    }, size=lambda cs: sum(c["total"] for c in cs.values()))
    time.sleep(CRAWL_DELAY)
    as_of, products = listing(get_text(THERAPIES), "Product & Trade Name")
    path = REFRESHED / "fda_cgt.json"
    known = json.loads(path.read_text(encoding="utf-8"))["products"] if path.exists() else {}
    counts, uses = therapies(products, known)
    for name, found in uses.items():
        if not found["use"]:
            print(f"No use found for {name}")
    save_refreshed("fda_cgt.json", {
        "source_id": "fda_cgt", "data_as_of": as_of, "retrieved_at": now(),
        "countries": {"USA": counts} if counts["total"] else {}, "products": uses,
    }, size=lambda cs: sum(c["total"] for c in cs.values()))


if __name__ == "__main__":
    main()
