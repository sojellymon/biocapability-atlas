"""Medicines approved by national regulators, tallied by therapeutic area.

One reader per country. Each returns the date of the data and its tally. Where the regulator gives an ATC code
for each product, atc.py does the rest. Brazil gives its own drug classes instead; see anvisa_classes.py. Approved says nothing about available or deliverable, or about where a
medicine is made.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections.abc import Callable
from datetime import datetime, timezone
from urllib.parse import urlencode

import anvisa_classes
import atc
import azerbaijan
import moldova
import ukraine
from common import REFRESHED, fetch, get_json, get_text, now, save_refreshed
from insight import join

FOLDER = "approvals"
Products = tuple[str, list[tuple[str, str]]]
Tally = tuple[str, dict]

CANADA = "https://health-products.canada.ca/api/drug/"


def canada_products(products: list[dict], classes: list[dict]) -> Products:
    held = {p["drug_code"] for p in products if p["class_name"] in ("Human", "Radiopharmaceutical")}
    return (max(p["last_update_date"] for p in products),
            [(c["tc_atc_number"] or "", c["tc_atc"] or "") for c in classes if c["drug_code"] in held])


def canada() -> Tally:
    products = [p for status in (1, 2) for p in get_json(f"{CANADA}drugproduct/?status={status}&lang=en&type=json")]  # approved, marketed
    as_of, coded = canada_products(products, get_json(f"{CANADA}therapeuticclass/?lang=en&type=json"))
    return as_of, atc.tally(coded)


SINGAPORE = "d_767279312753558cbf19d48344577084"
SINGAPORE_PAGE = f"https://data.gov.sg/datasets/{SINGAPORE}/view"


def singapore_name(ingredients: str | None) -> str:
    """Active ingredients without strengths or 'equivalent to' notes."""
    return " and ".join(re.split(r"\s*\d|\s+(?:eqv|eq|equivalent)\b|\s*[(\[]", part.strip(), flags=re.I)[0] for part in (ingredients or "").split("&&"))


def singapore_register() -> tuple[str, list[dict]]:
    """Every entry, with the date HSA last changed the list."""
    records: dict[int, dict] = {}
    total = 1
    while len(records) < total:
        query = urlencode({"resource_id": SINGAPORE, "limit": 5000, "offset": len(records), "sort": "_id"})
        got = get_json(f"https://data.gov.sg/api/action/datastore_search?{query}")["result"]
        total = got["total"]
        if not got["records"]:
            raise ValueError(f"only {len(records)} of {total} records returned")
        records |= {r["_id"]: r for r in got["records"]}
    changed = re.search(r'dateModified\W+(\d{4}-\d\d-\d\d)', get_text(SINGAPORE_PAGE))  # the records carry no date of their own
    if not changed:
        raise ValueError("no date on the dataset page")
    return changed[1], list(records.values())


def singapore() -> Tally:
    as_of, listed = singapore_register()
    return as_of, atc.tally(((r["ATCCode"] or "").replace(" ", ""), singapore_name(r["Activeingredients"])) for r in listed)


COLOMBIA = "https://www.datos.gov.co/"


def colombia() -> Tally:
    query = urlencode({"$select": "atc,descripcionatc,count(distinct expediente) as products", "$group": "atc,descripcionatc", "$order": "atc,descripcionatc",
                       "$where": "estadoregistro='Vigente' and estadocum='Activo' and muestramedica='No'", "$limit": 50000})
    groups = get_json(f"{COLOMBIA}resource/i7cb-raxc.json?{query}")
    changed = get_json(f"{COLOMBIA}api/views/i7cb-raxc.json")["rowsUpdatedAt"]
    return (datetime.fromtimestamp(changed, timezone.utc).date().isoformat(),
            atc.tally((g.get("atc", ""), g.get("descripcionatc", "")) for g in groups for _ in range(int(g["products"]))))


BRAZIL = "https://dados.anvisa.gov.br/dados/DADOS_ABERTOS_MEDICAMENTOS.csv"


def brazil() -> Tally:
    rows = csv.DictReader(io.StringIO(fetch(BRAZIL, "text/csv").decode("cp1252", "replace")), delimiter=";")
    return now()[:10], anvisa_classes.tally(rows)  # the file is rewritten daily and carries no date


def ukraine_list() -> Tally:
    as_of, rows = ukraine.register()
    return as_of, atc.tally(ukraine.approved(rows))


def moldova_list() -> Tally:
    as_of, listed = moldova.register()
    return as_of, atc.tally(moldova.approved(listed))


def azerbaijan_list() -> Tally:
    as_of, listed = azerbaijan.register()
    return as_of, atc.tally(azerbaijan.approved(listed))


SWITZERLAND = "https://ogd.swissmedic.cloud/ogd-arzneimittel/Daten/OGD.zip"  # the address opendata.swiss gives; never read swissmedic.ch itself
SWITZERLAND_PAGE = "https://opendata.swiss/en/dataset/daten-von-human-und-tierarzneimitteln/resource/179244d3-b03c-49ed-8746-006aa8dd5692"
# Swissmedic's product types for herbal, homeopathic and other complementary medicines
COMPLEMENTARY = {"A", "AKA", "AY", "BON", "GE", "H", "HOS", "KAO", "P", "SCH", "SP", "TC", "TI"}


def switzerland_products(medicines: list[dict], sequences: list[dict], names: dict[str, str]) -> list[tuple[str, str]]:
    """(ATC code, its English name) for each human medicine authorised for the Swiss market. Z is authorised and B authorised for a limited time."""
    in_force = {"Z", "B"}
    home = {s["ZULASSUNGSNUMMER"] for s in sequences if s["ZULASSUNGSSTATUS"] in in_force and s["ZULASSUNGSART"] != "E"}  # E is for export only
    return [(m["ATC_CODE"], names.get(m["ATC_CODE"], "")) for m in medicines
            if m["VERWENDUNG"] == "HAM" and m["ZULASSUNGSSTATUS"] in in_force and m["ZULASSUNGSNUMMER"] in home and m["HEILMITTEL_CODE"] not in COMPLEMENTARY]


def switzerland() -> Tally:
    with zipfile.ZipFile(io.BytesIO(fetch(SWITZERLAND, "application/zip"))) as z:
        def rows(name: str) -> list[dict]:
            return [{c.tag: c.text or "" for c in e} for e in ET.fromstring(z.read(f"OGD-{name}.XML"))]
        names = {r["ATC_CODE"]: r["ATC_INDIKATIONS_BESCHREIBUNG"] for r in rows("ATC-Codes")}
        return rows("Export-Datum")[0]["EXPORT_DATUM"], atc.tally(switzerland_products(rows("Praeparate"), rows("Sequenzen"), names))


# iso3: reader, source id, regulator, page a reader can open, language of the medicine names, what the area is read from
COUNTRIES: dict[str, tuple[Callable[[], Tally], str, str, str, str, str]] = {
    "AZE": (azerbaijan_list, "azerbaijan_register", "Azerbaijan's Ministry of Health", azerbaijan.PAGE, "", "ATC code"),
    "BRA": (brazil, "anvisa_medicines", "Anvisa", "https://dados.gov.br/dados/conjuntos-dados/medicamentos-registrados-no-brasil", "Portuguese", "drug class"),
    "CAN": (canada, "health_canada_dpd", "Health Canada", "https://health-products.canada.ca/dpd-bdpp/", "", "ATC code"),
    "CHE": (switzerland, "swissmedic_ogd", "Swissmedic", SWITZERLAND_PAGE, "", "ATC code"),
    "COL": (colombia, "invima_cum", "INVIMA", f"{COLOMBIA}d/i7cb-raxc", "Spanish", "ATC code"),
    "MDA": (moldova_list, "moldova_register", "Moldova's medicines agency", moldova.PAGE, "Latin or Romanian", "ATC code"),
    "SGP": (singapore, "hsa_products", "Singapore's Health Sciences Authority", SINGAPORE_PAGE, "", "ATC code"),
    "UKR": (ukraine_list, "ukraine_register", "Ukraine's Ministry of Health", ukraine.PAGE, "", "ATC code"),
}


def snapshots() -> dict[str, dict]:
    """Saved snapshots by country."""
    found = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((REFRESHED / FOLDER).glob("*.json"))]
    return {iso3: snap for snap in found for iso3 in snap["countries"]}


def inferred(iso3: str, snap: dict, area: str, n: int, named: list[str]) -> dict:
    """A proxy record, for a regulator that gives neither code nor class. Only the UK so far; see uk_approvals.py. Dated by the latest licence in the area."""
    return {
        "iso3": iso3, "dimension": "treatment", "item": area, "axis": "approved", "evidence_class": "proxy",
        "source_id": snap["source_id"], "record_url": snap["page"], "record_date": snap["countries"][iso3]["newest"][area], "reviewed_on": "",
        "summary": f"{snap['regulator']} has licensed products with {n} active ingredient{'s' * (n != 1)} in this area since January 2014{', such as' if n > len(named) else ':'} {join(named)}. "
                   "Its lists name no disease, so the area is inferred from the ingredient. Older licences, EU-wide ones and combinations are not counted, and some of these may have been withdrawn. "
                   "Approval does not show availability.",
    }


def stated(iso3: str, snap: dict, area: str, n: int, named: list[str]) -> dict:
    """An official record, for a regulator that states the use of each approval. Only Japan so far; see japan_approvals.py. Dated by the latest approval in the area."""
    return {
        "iso3": iso3, "dimension": "treatment", "item": area, "axis": "approved", "evidence_class": "official",
        "source_id": snap["source_id"], "record_url": snap["page"], "record_date": snap["countries"][iso3]["newest"][area], "reviewed_on": "",
        "summary": f"{snap['regulator']} lists {n} medicine{'s' * (n != 1)} approved for a use in this area since April 2004{', such as' if n > len(named) else ':'} {join(named)}. "
                   "The area is read from the use the list states. Each active ingredient or combination counts once. Generics and older approvals are not in the list, and some of these may have been withdrawn. "
                   "Approval does not show availability.",
    }


def evidence(snaps: dict[str, dict]) -> list[dict]:
    """One record per country and area for the approved axis: official, unless the area is inferred."""
    out = []
    for iso3, snap in snaps.items():
        c = snap["countries"][iso3]
        for area, n in c["area"].items():
            named = c["examples"][area]
            if snap.get("inferred"):
                out.append(inferred(iso3, snap, area, n, named))
                continue
            if snap.get("stated_use"):
                out.append(stated(iso3, snap, area, n, named))
                continue
            tongue = f" ({snap['language']} names)" if snap.get("language") and named else ""
            eg = f"{', such as' if n > len(named) else ':'} {join(named)}{tongue}" if named else ""
            out.append({
                "iso3": iso3, "dimension": "treatment", "item": area, "axis": "approved", "evidence_class": "official",
                "source_id": snap["source_id"], "record_url": snap["page"], "record_date": snap["data_as_of"], "reviewed_on": "",
                "summary": f"{snap['regulator']} lists {n} approved medicine{'s' * (n != 1)} in this area{eg}. The area is read from the {snap['basis']} {snap['regulator']} gives. "
                           f"Each active ingredient or combination counts once{', and two salts of one count as two' if iso3 == 'BRA' else ''}. Approval does not show availability.",
            })
    return out


def main() -> None:
    failed = []
    for iso3, (read, source_id, regulator, page, language, basis) in COUNTRIES.items():
        try:
            as_of, counted = read()
            save_refreshed(f"{FOLDER}/{iso3}.json", {
                "source_id": source_id, "regulator": regulator, "page": page, "language": language, "basis": basis, "data_as_of": as_of, "retrieved_at": now(),
                "countries": {iso3: counted} if counted["placed"] else {},
            }, size=lambda cs: sum(c["placed"] for c in cs.values()))
        except (Exception, SystemExit) as e:  # one regulator's failure must not stop the others
            print(f"{iso3}: {type(e).__name__}: {e}", file=sys.stderr)
            failed.append(iso3)
    if failed:
        raise SystemExit(f"national_approvals: kept the previous snapshot for {', '.join(failed)}")


if __name__ == "__main__":
    main()
