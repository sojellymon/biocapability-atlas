"""FDA: medicines approved in the United States, tallied by therapeutic area.

Drugs@FDA lists approvals but not what each is for, so the area comes from the
indications section of the current US label, joined on the application number. Both
come from openFDA.

A medicine is one active ingredient, or one fixed combination, with a brand or biologic
application (NDA or BLA) still marketed on prescription. Biosimilars count with their
reference product. Medicines now sold only as generics are left out, and so are those
sold without a prescription.

Drugs@FDA holds nothing from FDA's biologics centre (CBER). Where openFDA has a label for one of its
licences, such as a cell therapy or a plasma product, the licence is counted. openFDA has almost no
vaccine labels: vaccines, and the full list of cell and gene therapies, come from fda_biologics.py.
"""
from __future__ import annotations

import re
import time
from collections import defaultdict
from collections.abc import Iterable
from urllib.parse import urlencode

from common import get_json, matcher, now, save_refreshed, taxonomy
from fda_labels import KINDS, PAUSE

API = "https://api.fda.gov/drug/"
APPLICATIONS = ("drugsfda.json", "application_number:(NDA* OR BLA*)", 1000)
LABELS = ("label.json", f"openfda.application_number:(NDA* OR BLA*) AND {KINDS}", 100)
EXAMPLES = 3

# Text in an indications section that is not an indication.
LIMITS = re.compile(r"limitations? of use.*?(?=(?<![\d.(])\d{1,2}\.\d{1,2} [A-Z]|$)", re.I)
NOT_FOR = re.compile(r"\b(not (been )?(indicated|recommended|approved|established|intended|for (the )?(treatment|use))|should not|ha(s|ve) not been|is not"
                     r"|cardiovascular risk management|guide selection of therapy|additional (approved )?indications and effects|relative risk reduction|independent of their hypertension)\b", re.I)
# Phrases that share a word with an area without belonging to it.
MISLEADING = re.compile(r"heartburn|anaplastic lymphoma kinase|non-?\s?cystic fibrosis|bacterial collagenase|\w*tretinoin|retinoid|non-?\s?myeloid|infection,? as manifested by febrile neutropenia|mycosis fungoides|ocular hypertension|parathyroid|thrombopoietin|pyelonephritis|endocarditis|neonatal fc|gestational age|(term|preterm) neonates|"
                        r"prevent(ion of|ing)? pregnancy|allergic (or intolerant )?to|current cigarette smoking", re.I)


def everything(endpoint: str, query: str, page: int) -> list[dict]:
    """All results of a search. openFDA lets a search skip up to 25,000."""
    out: list[dict] = []
    total = 1
    while len(out) < total:
        time.sleep(PAUSE)
        got = get_json(f"{API}{endpoint}?{urlencode({'search': query, 'limit': page, 'skip': len(out)})}")
        total = got["meta"]["results"]["total"]
        out += got["results"]
        as_of = got["meta"]["last_updated"]
    return [r | {"as_of": as_of} for r in out]


def medicine(product: dict) -> tuple[str, ...]:
    """Active ingredients, without the four-letter suffix that tells biosimilars apart."""
    return tuple(sorted({re.sub(r"-[A-Z]{4}$", "", i["name"].upper().strip()) for i in product.get("active_ingredients") or []}))


def indications(label: dict) -> str:
    """What the label says the medicine is for, less its own names, its limits and standing text about other medicines."""
    text = re.sub(r"\s+", " ", " ".join(label.get("indications_and_usage", [])))
    text = LIMITS.sub(" ", text)
    text = " ".join(s for s in re.split(r"(?<=[.;:•]) ", text) if not NOT_FOR.search(s))
    for name in label["openfda"].get("brand_name", []):
        text = re.sub(rf"\b{re.escape(name)}\b", " ", text, flags=re.I)
    return MISLEADING.sub(" ", text)


def approved_on(application: dict) -> str:
    return min((s["submission_status_date"] for s in application.get("submissions", [])
                if s["submission_type"] == "ORIG" and s.get("submission_status") == "AP" and s.get("submission_status_date")), default="")


def tally(applications: Iterable[dict], labels: Iterable[dict]) -> dict:
    areas = matcher(taxonomy()["areas"])
    texts: dict[str, list[str]] = defaultdict(list)
    for label in labels:
        if text := indications(label).strip():
            for number in label["openfda"]["application_number"]:
                texts[number].append(text)
    listed, found, newest = set(), defaultdict(set), {}
    for a in applications:
        number = a["application_number"]
        listed.add(number)
        for product in a.get("products", []):
            name = medicine(product)
            if product.get("marketing_status") != "Prescription" or not name:
                continue
            found[name].add(number)
            if len(name) == 1 and number in texts:
                newest[name] = max(newest.get(name, ("", "", "")), (approved_on(a), number, product["brand_name"].title()))
    # Licences with a label but no Drugs@FDA entry are the biologics centre's.
    centre = {(n,): {n} for n in texts if n.startswith("BLA") and n not in listed}
    area: dict[str, int] = defaultdict(int)
    examples: dict[str, list] = defaultdict(list)
    placed = with_text = 0
    for name, numbers in (found | centre).items():
        said = [t for n in numbers for t in texts.get(n, [])]
        matched = [k for k, rx in areas.items() if any(rx.search(t) for t in said)]
        with_text += bool(said)
        placed += bool(matched)
        for k in matched:
            area[k] += 1
            if name in newest and any(areas[k].search(t[:400]) for t in texts[newest[name][1]]):
                examples[k].append(newest[name])
    return {"total": len(found) + len(centre), "biologics_centre": len(centre), "with_indication": with_text, "placed": placed, "area": dict(area),
            "examples": {k: [{"name": brand, "application": n} for _, n, brand in sorted(v, reverse=True)[:EXAMPLES]] for k, v in examples.items()}}


def main() -> None:
    applications, labels = everything(*APPLICATIONS), everything(*LABELS)
    for what, got, key in (("applications", applications, "application_number"), ("labels", labels, "id")):
        if len({r[key] for r in got}) < 0.99 * len(got):
            raise SystemExit(f"fda_approvals: {what} repeat across pages; keeping the previous snapshot")
    result = tally(applications, labels)
    save_refreshed("fda_approvals.json", {
        "source_id": "openfda_approvals", "data_as_of": min(applications[0]["as_of"], labels[0]["as_of"]), "retrieved_at": now(),
        "countries": {"USA": result} if result["placed"] else {},
    }, size=lambda cs: sum(sum(c["area"].values()) for c in cs.values()))


if __name__ == "__main__":
    main()
