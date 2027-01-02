"""Score the evidence and write the files the website reads.

atlas.json           what the globe, table and search need for every country; loaded at the start
country/XXX.json     everything held on one country; loaded when a reader opens or compares it
index/NAME.json      shared look-ups, such as company names; loaded only when asked for
download/            the spreadsheets readers can take away; see download.py
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterator
from datetime import date
from functools import partial
from statistics import median
from urllib.parse import urlencode

import anvisa_gmp
import azerbaijan
import bands
import companies
import download
import ema_sites
import eurostat
import fda_biologics
import fda_labels
import insight
import medicines
import modalities
import moldova
import national_approvals
import oecd
import overview
import reasons
import recognition
import ukraine
import who_deaths
import who_stats
from common import REFRESHED, ROOT, now, rows, taxonomy
from fda_labels import PHRASES, URL, naming, search, spellings

OUT = ROOT / "web" / "public" / "data"
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def months_since(iso: str, today: date) -> int:
    d = date.fromisoformat(iso)
    return (today.year - d.year) * 12 + today.month - d.month - (today.day < d.day)


def lapsed(e: dict, today: date, shelf: dict[str, int]) -> bool:
    return bool(e["record_date"]) and months_since(e["record_date"], today) > shelf[e["evidence_class"]]


def activity(trials: dict, bands: list[dict]) -> dict[str, dict]:
    """Open-trial count and band per modality and area. Research activity only: it never feeds a tier."""
    out = {}
    for dimension, group in (("modality", "modality"), ("treatment", "area")):
        for item, n in trials[group].items():
            out[f"{dimension}/{item}"] = {"trials": n, "band": max(i for i, b in enumerate(bands) if n >= b["from"])}
    return out


READ_WHOLE = {"ema_sites", "dailymed"}  # run by hand, but read the same way for every country, so not targeted searching
SHARED = {"ema_medicines"}  # one authorisation covers all 30 EU and EEA countries
TRADE = {"baci"}  # goods crossing a border: never evidence of where they were made, or of what patients get
THEMES = ("regulator", "research", "manufacturing", "treatment")


def coverage(c: dict, min_trials: int, min_started: int) -> list[str]:
    """Themes with enough data to describe. Measures how much is known, never how capable a country is."""
    recorded = {key.split("/")[0] for key, cell in c.get("cells", {}).items() if cell["evidence"]}
    has = {
        "regulator": bool(c["regulatory"] or c.get("transitional")),
        "research": overview.researched(c, min_trials, min_started),
        "manufacturing": "modality" in recorded or bool(c.get("decrs", {}).get("sites")),
        "treatment": "treatment" in recorded,
    }
    return [t for t in THEMES if has[t]]


TRANSITIONAL_UNTIL = date(2027, 3, 31)  # WHO's own end date for its transitional list; the build stops using it then


def transitional(table: list[dict], today: date) -> dict[str, dict]:
    """Regulators on WHO's transitional list. A label only: it feeds no band."""
    return {} if today > TRANSITIONAL_UNTIL else {r["iso3"]: {k: r[k] for k in ("authority", "source_id")} for r in table}


# Which entries the automatic scans can fill. A missing record there means a scan found nothing, not that nothing looked.
def scans() -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    special = [*fda_labels.NAMES, "plasma"]
    for item, axis in [(i, a) for a in PHRASES for i in special] + [("sm_api", "commercial_ds"), ("sm_dp", "commercial_dp"), ("fillfinish", "commercial_dp")]:
        out[f"modality/{item}/{axis}"].append("openfda_labels")
    for item, axis in [(i, a) for i in (*special, "vaccine", "mrna", "radio") for a in ("commercial_ds", "commercial_dp")] + [("sm_api", "commercial_ds"), ("sm_dp", "commercial_dp"), ("fillfinish", "commercial_dp")]:
        if (item, axis) not in OTHER_STEP:
            out[f"modality/{item}/{axis}"].append("dailymed")
    for item in [i for i, *_ in ema_sites.RULES] + [i for also in ema_sites.ALSO.values() for i in also]:
        out[f"modality/{item}/commercial_ds"].append("ema_sites")
    for key in ("vaccine/commercial_dp", "sm_api/commercial_ds", "peptide/commercial_ds", "peptide/commercial_dp", "sm_dp/commercial_dp", "fillfinish/commercial_dp"):
        out[f"modality/{key}"].append("who_pq")
    for key in ("sm_api/commercial_ds", "sm_dp/commercial_dp", "fillfinish/commercial_dp", "radio/commercial_dp"):
        out[f"modality/{key}"].append("anvisa_gmp")
    for item in (*fda_labels.NAMES, "plasma", "vaccine", "mrna", "radio", "sm_dp", "fillfinish"):
        out[f"modality/{item}/commercial_dp"] += ["ukraine_register", "moldova_register", "hsa_products", "azerbaijan_register"]
    out["modality/sm_api/commercial_ds"].append("ukraine_register")
    return dict(sorted(out.items()))


EMA_PAGE = "https://www.ema.europa.eu/en/medicines/download-medicine-data"


def ema_evidence(snap: dict) -> list[dict]:
    """One official record per EEA country and area for the approved axis, from the EMA snapshot."""
    return [{
        "iso3": iso3, "dimension": "treatment", "item": area, "axis": "approved", "evidence_class": "official",
        "source_id": snap["source_id"], "record_url": EMA_PAGE, "record_date": snap["data_as_of"], "reviewed_on": "",
        "summary": f"{n} medicine{'s' * (n != 1)} authorised centrally by the European Commission and listed by EMA {'have' if n != 1 else 'has'} a "
                   f"disease term in this area. Generics or biosimilars among them: {c['copies'].get(area, 0)}. "
                   "The authorisation is shared by all 30 EU and EEA countries. It does not show local availability.",
    } for iso3, c in snap["countries"].items() for area, n in c["area"].items()]


def fda_approval_evidence(snap: dict) -> list[dict]:
    """One official record per area for the approved axis in the US. The link opens the labels of the medicines named."""
    out = []
    for iso3, c in snap["countries"].items():
        for area, n in c["area"].items():
            named = c["examples"].get(area, [])
            query = urlencode({"search": f"openfda.application_number:({' OR '.join(e['application'] for e in named)})", "limit": 5}) if named else "limit=1"
            eg = f", such as {insight.join([e['name'] for e in named])}" if named else ""
            out.append({
                "iso3": iso3, "dimension": "treatment", "item": area, "axis": "approved", "evidence_class": "official",
                "source_id": snap["source_id"], "record_url": f"{URL}?{query}", "record_date": snap["data_as_of"], "reviewed_on": "",
                "summary": f"{n} prescription medicine{'s' * (n != 1)} approved by FDA {'have' if n != 1 else 'has'} a label that mentions a disease in this area{eg}. "
                           "Each active ingredient or combination counts once. Vaccines are on a separate FDA list, and medicines sold only as generics are left out. "
                           "Approval does not show availability.",
            })
    return out


def fda_biologic_evidence(vaccines: dict | None, therapies: dict | None) -> list[dict]:
    """Official records for the approved axis in the US from the biologics centre's two lists."""
    out = []

    def add(snap: dict, iso3: str, area: str, url: str, summary: str) -> None:
        out.append({"iso3": iso3, "dimension": "treatment", "item": area, "axis": "approved", "evidence_class": "official", "source_id": snap["source_id"],
                    "record_url": url, "record_date": snap["data_as_of"], "reviewed_on": "", "summary": f"{summary} It does not show availability."})

    for iso3, c in (vaccines or {"countries": {}})["countries"].items():
        add(vaccines, iso3, "infect", fda_biologics.VACCINES, f"FDA lists {c['total']} vaccines licensed in the US. The list keeps some that are no longer sold.")
    for iso3, c in (therapies or {"countries": {}})["countries"].items():
        for area, n in c["area"].items():
            add(therapies, iso3, area, fda_biologics.THERAPIES,
                f"{n} of the {c['total']} cell and gene therapies on FDA's approved list {'have' if n != 1 else 'has'} a use that mentions a disease in this area{', such as' if n > len(c['examples'][area]) else ':'} {insight.join(c['examples'][area])}. "
                "Some also count in the FDA total taken from labels.")
    return out


PQ_PAGE = "https://extranet.who.int/prequal/"
PQ_WORDS = {
    "vaccine": ("proxy", PQ_PAGE + "vaccines/prequalified-vaccines",
                "WHO's prequalified vaccines list links {n} manufacturer{s} to this country, by company address or responsible regulator. It does not say where each step is done."),
    "api": ("official", PQ_PAGE + "medicines/prequalified/active-pharmaceutical-ingredients",
            "WHO's prequalified APIs list has {n} supplier{s} with a manufacturing site here."),
    "fpp": ("official", PQ_PAGE + "medicines/prequalified/finished-pharmaceutical-products",
            "WHO's prequalified medicines list has {n} supplier{s} with a finished-product manufacturing site here."),
}


def who_pq_evidence(snap: dict) -> list[dict]:
    """Manufacturing records from the WHO prequalification snapshot, as counts of makers per country."""
    out = []
    for iso3, counts in snap["countries"].items():
        for key, n in counts.items():
            kind, item, axis = key.split("/")
            cls, url, words = PQ_WORDS[kind]
            out.append({
                "iso3": iso3, "dimension": "modality", "item": item, "axis": axis, "evidence_class": cls,
                "source_id": snap["source_id"], "record_url": url, "record_date": snap["data_as_of"], "reviewed_on": "",
                "summary": words.format(n=n, s="s" * (n != 1)),
            })
    return out


NCD_PAGE = "https://www.who.int/data/gho/data/themes/topics/noncommunicable-diseases-national-capacity"


def who_ncd_evidence(snap: dict) -> list[dict]:
    """Treatment records from WHO's survey of governments. Only a Yes makes a record; a No in the same cell is quoted beside it."""
    year = snap["data_as_of"]
    out = []
    for iso3, cells in snap["countries"].items():
        for key, said in cells.items():
            if not said["yes"]:
                continue
            item, axis = key.split("/")
            not_general = f" Reported as not generally available: {', '.join(said['no'])}." if said["no"] else ""
            out.append({
                "iso3": iso3, "dimension": "treatment", "item": item, "axis": axis, "evidence_class": "proxy",
                "source_id": snap["source_id"], "record_url": NCD_PAGE, "record_date": f"{year}-12-31", "reviewed_on": "",
                "summary": f"In WHO's {year} survey the government reported these as generally available in the public sector: "
                           f"{', '.join(said['yes'])}.{not_general} Self-reported.",
            })
    return out


def who_stats_evidence(snap: dict) -> list[dict]:
    """Treatment records from WHO's routine statistics. Always proxies: countries report on themselves, or WHO estimates."""
    out = []
    for iso3, figures in snap["countries"].items():
        for code, x in figures.items():
            cell, words = who_stats.INDICATORS[code]
            item, axis = cell.split("/")
            query = urlencode({"$filter": f"SpatialDim eq '{iso3}' and TimeDim eq {x['year']}"}, safe="$")
            out.append({
                "iso3": iso3, "dimension": "treatment", "item": item, "axis": axis, "evidence_class": "proxy",
                "source_id": snap["source_id"], "record_url": f"{who_stats.URL}{code}?{query}", "record_date": f"{x['year']}-12-31", "reviewed_on": "",
                "summary": words.format(n=f"{round(x['value'], 1):,g}" if x["value"] < 1000 else f"{x['value']:,.0f}", year=x["year"]),
            })
    return out


def eurostat_evidence(snap: dict) -> list[dict]:
    """Treatment records from Eurostat's counts of operations. Proxies: the area is inferred from the operation."""
    out = []
    code_of = {iso3: code for code, iso3 in eurostat.PLACES.items()}
    for iso3, figures in snap["countries"].items():
        for key, x in figures.items():
            dataset, _, code = key.partition("/")
            area, *words = eurostat.OPERATIONS[dataset, code or None]
            out.append({
                "iso3": iso3, "dimension": "treatment", "item": area, "axis": "deliverable", "evidence_class": "proxy",
                "source_id": snap["source_id"], "record_url": eurostat.query(dataset, code, geo=code_of[iso3], time=str(x["year"])),
                "record_date": f"{x['year']}-12-31", "reviewed_on": "",
                "summary": f"{words[0][0].upper()}{words[0][1:]} in {x['year']}, in national figures reported to Eurostat: {x['value']:,.0f}.{words[1]}",
            })
    return out


def oecd_evidence(snap: dict, in_eurostat: set[str]) -> list[dict]:
    """Treatment records from the OECD's figures on medicines used and operations done. Proxies: the area is inferred.

    Operations are left out where Eurostat has them, because both print the same national return.
    """
    out = []
    for iso3, kinds in snap["countries"].items():
        for kind, figures in kinds.items():
            if kind == "operations" and iso3 in in_eurostat:
                continue
            for code, x in figures.items():
                area, words, *caution = (oecd.MEDICINES if kind == "medicines" else oecd.OPERATIONS)[code]
                head = f"{words[0].upper()}{words[1:]}"
                if kind == "medicines":
                    says = f"{head} used in {x['year']}, in national figures reported to the OECD: {x['value']:,g} daily doses a day for every 1,000 people."
                else:
                    says = f"{head} in {x['year']}, in national figures reported to the OECD: {x['value']:,.0f}{', hospital inpatients only' if x.get('inpatients') else ''}.{caution[0]}"
                out.append({
                    "iso3": iso3, "dimension": "treatment", "item": area, "axis": "available" if kind == "medicines" else "deliverable", "evidence_class": "proxy",
                    "source_id": snap["source_id"], "record_url": oecd.query(kind, code, iso3, startPeriod=str(x["year"]), endPeriod=str(x["year"])),
                    "record_date": f"{x['year']}-12-31", "reviewed_on": "",
                    "summary": says + (" The OECD notes that this country counts them differently." if x.get("differs") else ""),
                })
    return out


LABEL_WORDS = {
    "commercial_dp": "Current US prescription labels name this country as where {n} medicine{s} in this group {are} made, such as {eg}. "
                     "Labels do not always say which manufacturing step.",
    "commercial_ds": "Current US prescription labels name this country as the origin of {n} medicine{s} in this group, such as {eg}. "
                     "Customs origin usually follows the active ingredient, so the step is inferred.",
}


def fda_label_evidence(snap: dict) -> list[dict]:
    """Manufacturing records from US drug labels. Always proxies: the label names a country, and the step is inferred."""
    out = []
    for iso3, cells in snap["countries"].items():
        for key, found in cells.items():
            item, axis = key.split("/")
            n = found["medicines"]
            query = urlencode({"search": search(spellings(iso3), PHRASES[axis], snap["from"], naming(found["examples"])), "limit": 5})
            out.append({
                "iso3": iso3, "dimension": "modality", "item": item, "axis": axis, "evidence_class": "proxy",
                "source_id": snap["source_id"], "record_url": f"{URL}?{query}", "record_date": snap["data_as_of"], "reviewed_on": "",
                "summary": LABEL_WORDS[axis].format(n=n, s="s" * (n != 1), are="are" if n != 1 else "is", eg=", ".join(found["examples"])),
            })
    return out


# Listed makers whose medicine does not show the modality of their step. Left out of the grades, though the company list still names them.
OTHER_STEP = {("radio", "commercial_ds"), ("adc", "commercial_ds")}  # often the maker of a precursor, an isotope or the attached small molecule
NOT_SHOWN = re.compile(r"^water$|^anticoagulant|voretigene")  # diluent, blood-bag fluid, and a kit whose listed maker may only make the diluent


def us_label_evidence(snap: dict) -> list[dict]:
    """Manufacturing records from the makers listed on US labels, placed by FDA registration. No company names, and always proxies."""
    out = []
    for iso3, firms in snap["countries"].items():
        held: dict[str, dict[str, str]] = defaultdict(dict)
        for makes in firms.values():
            for cell, medicines in makes.items():
                item = cell.split("/")[0]
                if tuple(cell.split("/")) not in OTHER_STEP:
                    held[cell] |= {m: label for m, label in medicines.items() if not NOT_SHOWN.search(m) and not (item == "plasma" and "recombinant)" in m)}
        for cell, medicines in sorted(held.items()):
            if not medicines:
                continue
            item, axis = cell.split("/")
            n, shown = len(medicines), sorted(medicines, key=lambda m: (len(m), m))[:3]
            step = "the active ingredient of" if axis == "commercial_ds" else "the finished product for"
            out.append({
                "iso3": iso3, "dimension": "modality", "item": item, "axis": axis, "evidence_class": "proxy",
                "source_id": snap["source_id"], "record_url": companies.LABEL + medicines[shown[0]], "record_date": snap["data_as_of"], "reviewed_on": "",
                "summary": f"Current US labels list a maker here of {step} {n} medicine{'s' * (n != 1)} in this group{', such as' if n > len(shown) else ':'} {insight.join(shown)}. "
                           f"The type is read from the medicine's name. The link opens the label for {shown[0]}.",
            })
    return out


def ema_site_evidence(snap: dict) -> list[dict]:
    """Official drug-substance records from EMA product information, one per country and modality."""
    return [{
        "iso3": iso3, "dimension": "modality", "item": item, "axis": "commercial_ds", "evidence_class": "official",
        "source_id": snap["source_id"], "record_url": EMA_PAGE, "record_date": snap["data_as_of"], "reviewed_on": "",
        "summary": f"EMA product information names a maker of the active substance in this country for {n} EU-authorised medicine{'s' * (n != 1)} "
                   f"of this type. It does not show current output.",
    } for iso3, items in snap["countries"].items() for item, n in items.items()]


ANVISA_WORDS = {
    "sm_api": "chemical active ingredients", "sm_dp": "non-sterile medicines", "fillfinish": "sterile medicines", "radio": "radiopharmaceuticals",
}


def anvisa_evidence(snap: dict, today: date) -> list[dict]:
    """Official manufacturing records from Brazil's GMP certificates in date at the build, as counts of companies per country."""
    held: dict[tuple, set[str]] = defaultdict(set)
    for name, iso3, item, axis, _, until in snap["certificates"]:
        if date.fromisoformat(until) >= today:
            held[iso3, item, axis].add(companies.fold(companies.tidy(name)))
    return [{
        "iso3": iso3, "dimension": "modality", "item": item, "axis": axis, "evidence_class": "official",
        # The finished-medicine file stopped gaining certificates, so its records carry the date it was last current.
        "source_id": snap["source_id"], "record_url": anvisa_gmp.FOLDER, "record_date": snap["data_as_of"] if axis == "commercial_ds" else anvisa_gmp.FINISHED_UNTIL, "reviewed_on": "",
        "summary": f"{len(names)} {'companies have' if len(names) != 1 else 'company has'} a plant here with a GMP certificate from Anvisa, Brazil's regulator, for {ANVISA_WORDS[item]}. "
                   "It does not show current output, and plants that do not supply Brazil are not listed.",
    } for (iso3, item, axis), names in sorted(held.items())]


def ukraine_evidence(snap: dict) -> list[dict]:
    """Manufacturing records from Ukraine's medicine register: official where it states a production step, proxy where it only names the maker."""
    out = []
    for iso3, cells in snap["countries"].items():
        for cell, x in cells.items():
            item, axis = cell.split("/")
            n = x["medicines"]
            what = f"active ingredient{'s' * (n != 1)}" if item == "sm_api" else f"medicine{'s' * (n != 1)} of this type"
            step = ("The register does not say what the maker does, so it may only release batches." if not x["stated"]
                    else "These are entries for the active ingredient itself." if item == "sm_api" else "The register says production is done here.")
            out.append({
                "iso3": iso3, "dimension": "modality", "item": item, "axis": axis, "evidence_class": "official" if x["stated"] else "proxy",
                "source_id": snap["source_id"], "record_url": ukraine.PAGE, "record_date": snap["data_as_of"], "reviewed_on": "",
                "summary": f"Ukraine's medicine register names a maker here for {n} {what}{', such as' if n > len(x['examples']) else ':'} {insight.join(x['examples'])}. "
                           f"{step} It does not show current output.",
            })
    return out


def moldova_evidence(snap: dict) -> list[dict]:
    """Manufacturing records from Moldova's medicine register. Always a proxy: it names the maker but not what the maker does."""
    return [{
        "iso3": iso3, "dimension": "modality", "item": cell.split("/")[0], "axis": cell.split("/")[1], "evidence_class": "proxy",
        "source_id": snap["source_id"], "record_url": moldova.PAGE, "record_date": snap["data_as_of"], "reviewed_on": "",
        "summary": f"Moldova's medicine register names a firm here as the only maker of {(n := x['medicines'])} medicine{'s' * (n != 1)} of this type{', such as' if n > len(x['examples']) else ':'} {insight.join(x['examples'])}. "
                   "The register does not say what the maker does, so it may only release batches. It does not show current output.",
    } for iso3, cells in snap["countries"].items() for cell, x in cells.items()]


# Registers read with kinds.py: what to call each, and the page a reader can open.
REGISTERS = {
    "singapore_makers": ("Singapore's list of registered medicines", national_approvals.SINGAPORE_PAGE),
    "azerbaijan_makers": ("Azerbaijan's medicine register", azerbaijan.PAGE),
}


# Registers whose snapshots keep the makers' names, and the page a reader can open.
NAMING_REGISTERS = {"singapore_makers": national_approvals.SINGAPORE_PAGE, "azerbaijan_makers": azerbaijan.PAGE, "moldova_makers": moldova.PAGE, "ukraine_makers": ukraine.PAGE,
                    "colombia_makers": f"{national_approvals.COLOMBIA}d/i7cb-raxc"}


def register_evidence(key: str, snap: dict) -> list[dict]:
    """Manufacturing records from a medicine register: official where it states a production step, proxy where it only names the maker."""
    out = []
    for iso3, cells in snap["countries"].items():
        for cell, x in cells.items():
            item, axis = cell.split("/")
            n, named = x["medicines"], x["examples"]
            eg = f"{', such as' if n > len(named) else ':'} {insight.join(named)}" if named else ""
            out.append({
                "iso3": iso3, "dimension": "modality", "item": item, "axis": axis, "evidence_class": "official" if x["stated"] else "proxy",
                "source_id": snap["source_id"], "record_url": REGISTERS[key][1], "record_date": snap["data_as_of"], "reviewed_on": "",
                "summary": f"{REGISTERS[key][0]} names a maker here for {n} medicine{'s' * (n != 1)} of this type{eg}. "
                           f"{'It says production is done here.' if x['stated'] else 'It does not say what the maker does, which may be only releasing batches.'} It does not show current output.",
            })
    return out


def colombia_evidence(snap: dict) -> list[dict]:
    """Official manufacturing records for Colombia alone: the licence itself is to make the product there."""
    return [{
        "iso3": iso3, "dimension": "modality", "item": cell.split("/")[0], "axis": cell.split("/")[1], "evidence_class": "official",
        "source_id": snap["source_id"], "record_url": f"{national_approvals.COLOMBIA}d/i7cb-raxc", "record_date": snap["data_as_of"], "reviewed_on": "",
        "summary": f"INVIMA's list shows {(n := x['medicines'])} medicine{'s' * (n != 1)} of this type licensed to be made in Colombia{', such as' if n > len(x['examples']) else ':'} {insight.join(x['examples'])} (Spanish names). "
                   "It does not show current output.",
    } for iso3, cells in snap["countries"].items() for cell, x in cells.items()]


def who_api_site_evidence(makers: dict, lists: dict) -> list[dict]:
    """Official drug-substance records from WHO's medicine pages, which name the API sites of each finished product.

    Only for entries that WHO's own API list does not already fill, so a maker is not recorded twice.
    """
    held: dict[tuple, set[str]] = defaultdict(set)
    for p in makers["products"].values():
        for step, name, iso3 in p["sites"]:
            item = p["items"].get(step)
            if p["kind"] != "fpp" or step != "commercial_ds" or companies.NOT_THE_MAKER.search(name) or f"api/{item}/{step}" in lists["countries"].get(iso3, {}):
                continue
            held[iso3, item].add(companies.fold(companies.tidy(name)))
    return [{
        "iso3": iso3, "dimension": "modality", "item": item, "axis": "commercial_ds", "evidence_class": "official",
        "source_id": makers["source_id"], "record_url": PQ_PAGE + "medicines/prequalified/finished-pharmaceutical-products", "record_date": makers["data_as_of"], "reviewed_on": "",
        "summary": f"WHO's pages for prequalified medicines name {len(names)} active-ingredient manufacturer{'s' * (len(names) != 1)} with a site here.",
    } for (iso3, item), names in sorted(held.items())]


# Two readings of the same US labels are one source when counting agreement.
SAME_ORIGIN = {"dailymed": "us labels", "openfda_labels": "us labels"}


def score(items: list[dict], searched: bool, today: date, shelf: dict[str, int]) -> dict:
    """Tier for one cell. The rules are written out in docs/scoring.md; keep the two in step."""
    if not items:
        return {"tier": "T0" if searched else "NA", "confidence": None}
    dated = [e for e in items if e["record_date"]]
    in_date = [e for e in dated if not lapsed(e, today, shelf)]
    official = [e for e in in_date if e["evidence_class"] == "official"]
    if official:
        age = min(months_since(e["record_date"], today) for e in official)
        return {"tier": "T1", "confidence": "High" if age <= 12 else "Medium"}
    lapsed_official = any(e["evidence_class"] == "official" for e in dated)
    if lapsed_official or len({SAME_ORIGIN.get(e["source_id"], e["source_id"]) for e in in_date}) >= 2:
        return {"tier": "T2", "confidence": "Medium"}
    return {"tier": "T3", "confidence": "Low"}


def evenly_gathered(c: dict, automated: set[str], today: date, shelf: dict[str, int]) -> dict:
    """The country without what only searching by hand found, graded again. Used to see whether a band rests on it.

    Records from automated sources stay, and so do official records in date: a regulator's own record is firm however it was found.
    """
    cells = {}
    for key, cell in c.get("cells", {}).items():
        kept = [e for e in cell["evidence"] if e["source_id"] in automated or (e["evidence_class"] == "official" and e["record_date"] and not lapsed(e, today, shelf))]
        cells[key] = cell | score(kept, False, today, shelf) | {"evidence": kept}
    return c | {"cells": cells}


def row_label(table: str, r: dict) -> str:
    """Give a curated row's file and line, or what an imported row says."""
    return getattr(r, "where", "") or " ".join([table, *(r[k] for k in ("iso3", "item", "axis", "record_url") if r.get(k))])


def by_source_id(table: list[dict]) -> dict[str, dict]:
    ids = [r["source_id"] for r in table]
    if repeated := sorted({i for i in ids if ids.count(i) > 1}):
        raise SystemExit(f"sources: listed more than once: {', '.join(repeated)}")
    return dict(zip(ids, table))


def validate(evidence: list[dict], searched: list[dict], regulatory: list[dict], tax: dict,
             known: set[str], sources: dict[str, dict]) -> None:
    errors = []
    axes = {"modality": tax["modality_axes"], "treatment": tax["treatment_axes"]}
    things = {"modality": tax["modalities"], "treatment": tax["areas"]}
    for name, table in (("evidence", evidence), ("searched", searched)):
        for r in table:
            where = row_label(name, r)
            if r["iso3"] not in known:
                errors.append(f"{where}: unknown country {r['iso3']!r}")
            if r["dimension"] not in axes:
                errors.append(f"{where}: unknown dimension {r['dimension']!r}")
                continue
            if r["item"] not in things[r["dimension"]]:
                errors.append(f"{where}: unknown item {r['item']!r}")
            if r["axis"] not in axes[r["dimension"]]:
                errors.append(f"{where}: unknown axis {r['axis']!r}")
            elif r["dimension"] == "modality" and r["item"] in tax["modalities"] and r["axis"] not in insight.stages(tax, r["item"]):
                errors.append(f"{where}: {r['item']!r} has no {r['axis']!r} stage")
    for r in evidence:
        where = row_label("evidence", r)
        if r["evidence_class"] not in tax["shelf_life_months"]:
            errors.append(f"{where}: unknown evidence_class {r['evidence_class']!r}")
        if r["source_id"] in TRADE:
            errors.append(f"{where}: {r['source_id']!r} is trade data, which is never evidence")
        if not r["record_url"].startswith("https://"):
            errors.append(f"{where}: record_url must be an https link")
        for col in ("record_date", "reviewed_on"):
            if r[col] and not ISO_DATE.fullmatch(r[col]):
                errors.append(f"{where}: {col} must be YYYY-MM-DD")
    for name, table in (("evidence", evidence), ("regulatory", regulatory)):
        for r in table:
            status = sources.get(r["source_id"], {}).get("status")
            if status != "live":
                errors.append(f"{row_label(name, r)}: source {r['source_id']!r} is {status or 'not listed'}, not live")
    if errors:
        raise SystemExit("\n".join(errors))


PAPER = re.compile(r"^https://(doi\.org|pmc\.ncbi\.nlm\.nih\.gov|pubmed\.ncbi\.nlm\.nih\.gov)/")
PUBLISHED = re.compile(r"\b(an?|the|this|published|published in) (19|20)\d\d\b", re.I)
YEAR = re.compile(r"(?<![\d,.])(?:19|20)\d\d(?![\d,]\d)")


def study_years(r: dict) -> list[int | None] | None:
    """The first and last year a study covers, read from its one-sentence summary. None if the summary gives no year.

    The last is None when the summary gives only a start, as in "since 2016". Years that say when the paper came out do not count."""
    text = PUBLISHED.sub(" ", r["summary"])
    years = sorted(y for y in map(int, YEAR.findall(text)) if y <= int(r["record_date"][:4] or 9999))
    if not years:
        return None
    first = years[0]
    started = years[0] == years[-1] and re.search(rf"\b(since|after|from)( \w+)? {first}\b", text, re.I)
    return [first, None if started else years[-1]]


def outline(items: list[dict]) -> dict:
    """How many records an entry has, their dates and sources, for views that do not load the records themselves."""
    dates = sorted(e["record_date"] for e in items if e["record_date"])
    out: dict = {"records": len(items), "sources": sorted({e["source_id"] for e in items})}
    return out | ({"dates": [dates[0], dates[-1]]} if dates else {})


# Copied whole into the shared file. Anything else set on a country stays in its own file unless `summary` adds it.
SHARED_KEYS = ("name", "region", "regulatory", "transitional", "activity", "trends", "coverage", "decrs")


def summary(c: dict) -> dict:
    """The part of a country that the globe, table and search need. Keep it small: every reader loads it for every country."""
    out = {k: c[k] for k in SHARED_KEYS if k in c}
    out["overview"] = {k: c["overview"][k] for k in ("band", "provisional", "borderline") if k in c["overview"]} | ({"relies": True} if "without_searches" in c["overview"] else {})
    out["profile"] = {q: {k: a[k] for k in ("headline", "status", "support", "well") if k in a} for q, a in c["profile"].items()}
    if "trends" in out:
        out["trends"] = {k: v for k, v in out["trends"].items() if k != "modality"}  # only the country's own page needs it
    if "trials" in c:
        out["trials"] = {"total": c["trials"]["total"]}
    if "published_trials" in c:
        out["published_trials"] = {"total": c["published_trials"]["total"]}
    if "cells" in c:
        out["cells"] = {k: {f: x[f] for f in ("tier", "shared", "records", "sources", "dates") if f in x} for k, x in c["cells"].items()}
    return out


def heading_sources(countries: dict) -> dict[str, list[str]]:
    """The sources behind each table column, for its date. The research headline rests on its first line only."""
    out: dict[str, set] = defaultdict(set)
    for c in countries.values():
        for q, a in c["profile"].items():
            for line in a["lines"][:1] if q == "research" else a["lines"]:
                out[q].update(line["sources"])
    return {q: sorted(ids) for q, ids in out.items()}


def shelf(name: str) -> str:
    """The file a company or medicine is in: its first letter, or 0 for a digit. `shelf` in web/src/search.js must agree."""
    first = re.search(r"[a-z0-9]", "".join(ch for ch in unicodedata.normalize("NFD", name) if not unicodedata.combining(ch)).lower())
    return first[0].upper() if first and first[0].isalpha() else "0"


def by_company(countries: dict[str, dict]) -> dict[str, dict]:
    """What each company is named for, country by country, split by first letter. The same records as in the country files."""
    out: dict[str, dict] = {}
    for iso3, c in sorted(countries.items(), key=lambda kv: kv[1]["name"]):
        for x in c.get("companies", []):
            said = [r for r in c.get("capacity", []) if r["company"] == x["name"]]
            out.setdefault(shelf(x["name"]), {}).setdefault(x["name"], []).append({"iso3": iso3, "makes": x["makes"]} | ({"capacity": said} if said else {}))
    return out


def by_shelf(named: dict[str, dict]) -> dict[str, dict]:
    out: dict[str, dict] = defaultdict(dict)
    for name, x in named.items():
        out[shelf(name)][name] = x
    return dict(out)


def files(atlas: dict) -> dict[str, dict]:
    """Every file to publish, by path."""
    shared = {k: v for k, v in atlas.items() if k not in ("indexes", "medicines")} | {
        "countries": {iso3: summary(c) for iso3, c in atlas["countries"].items()},
        "heading_sources": heading_sources(atlas["countries"]),
    }
    return {"atlas.json": shared} | {f"country/{k}.json": c for k, c in atlas["countries"].items()} | {f"index/{k}.json": x for k, x in atlas["indexes"].items()} \
        | {f"company/{k}.json": x for k, x in by_company(atlas["countries"]).items()} \
        | {f"medicine/{k}.json": x for k, x in by_shelf(atlas["medicines"]).items()}


def maker_records() -> Iterator[tuple]:
    """Companies named as makers, from the sources that name them. All are checked as live in build()."""
    for name, records in (("ema_sites", companies.ema_records), ("who_makers", companies.who_records), ("us_labels", companies.us_records), ("anvisa_gmp", companies.anvisa_records)):
        path = REFRESHED / f"{name}.json"
        if path.exists():
            yield from records(json.loads(path.read_text(encoding="utf-8")))
    for name, page in NAMING_REGISTERS.items():
        path = REFRESHED / f"{name}.json"
        if path.exists():
            yield from companies.register_records(json.loads(path.read_text(encoding="utf-8")), page)


# Snapshots the build reads by name. One per line, in alphabetical order, so that two new sources rarely touch the same line.
SNAPSHOTS = (
    "anzctr",
    "anvisa_gmp",
    "ctis",
    "decrs",
    "fda_approvals",
    "fda_cgt",
    "fda_vaccines",
    "income",
    "industry_eurostat",
    "industry_oecd",
    "korea_trials",
    "openalex",
    "patents",
    "population",
    "published_trials",
    "shortages_fda",
    "shortages_ema",
    "trends",
    "trials",
    "uhc",
    "umin",
    "us_labels",
    "who_deaths",
)


def burden(countries: dict, least: int) -> list[dict]:
    """The causes of death set beside trial areas, with the middle share of deaths among countries with enough trials."""
    enough = [c["who_deaths"] for c in countries.values() if "who_deaths" in c and c.get("trials", {}).get("total", 0) >= least]
    return [{"key": key, "label": label, "areas": areas, "typical": round(median(d[key] for d in enough), 4) if enough else None} for key, label, areas in who_deaths.CAUSES.values()]


def build(today: date) -> dict:
    tax = taxonomy()
    places = rows("countries.csv")
    countries = {r["iso3"]: r["name"] for r in places}
    region = {r["iso3"]: r["region"] for r in places}
    sources = by_source_id(rows("sources.csv"))
    evidence, searched, regulatory = rows("evidence.csv"), rows("searched.csv"), rows("regulatory.csv")
    listed_interim = rows("transitional.csv")
    interim = transitional(listed_interim, today)

    refreshed = {}
    for key in SNAPSHOTS:
        path = REFRESHED / f"{key}.json"
        refreshed[key] = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    snapshots = dict(refreshed)
    for name, to_evidence in (("ema", ema_evidence), ("who_pq", who_pq_evidence), ("who_ncd", who_ncd_evidence), ("who_stats", who_stats_evidence), ("eurostat", eurostat_evidence), ("fda_labels", fda_label_evidence), ("ema_sites", ema_site_evidence), ("ukraine_makers", ukraine_evidence), ("moldova_makers", moldova_evidence), ("colombia_makers", colombia_evidence),
                              *((key, partial(register_evidence, key)) for key in REGISTERS)):
        path = REFRESHED / f"{name}.json"
        if path.exists():
            snapshots[name] = json.loads(path.read_text(encoding="utf-8"))
            evidence = evidence + to_evidence(snapshots[name])
    if (path := REFRESHED / "oecd.json").exists():
        snapshots["oecd"] = json.loads(path.read_text(encoding="utf-8"))
        evidence = evidence + oecd_evidence(snapshots["oecd"], set((snapshots.get("eurostat") or {"countries": {}})["countries"]))
    if refreshed["us_labels"]:
        evidence = evidence + us_label_evidence(refreshed["us_labels"])
    if refreshed["anvisa_gmp"]:
        evidence = evidence + anvisa_evidence(refreshed["anvisa_gmp"], today)
    if (path := REFRESHED / "who_makers.json").exists() and "who_pq" in snapshots:
        evidence = evidence + who_api_site_evidence(json.loads(path.read_text(encoding="utf-8")), snapshots["who_pq"])
    if refreshed["fda_approvals"]:
        evidence = evidence + fda_approval_evidence(refreshed["fda_approvals"])
    evidence = evidence + fda_biologic_evidence(refreshed["fda_vaccines"], refreshed["fda_cgt"])
    national = national_approvals.snapshots()
    snapshots |= national
    evidence = evidence + national_approvals.evidence(national)
    validate(evidence, searched, regulatory, tax, set(countries), sources)
    for r in listed_interim:
        if r["iso3"] not in countries or sources.get(r["source_id"], {}).get("status") != "live":
            raise SystemExit(f"{row_label('transitional', r)}: unknown country or source not live")
    path = REFRESHED / "trade.json"
    trade = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    for name, snap in (snapshots | {"trade": trade}).items():
        if snap and sources.get(snap["source_id"], {}).get("status") != "live":
            raise SystemExit(f"{name}.json: source {snap['source_id']!r} is not live")

    cells: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    for e in evidence:
        cells[e["iso3"]]["/".join((e["dimension"], e["item"], e["axis"]))].append(e)
    looked = {(s["iso3"], "/".join((s["dimension"], s["item"], s["axis"]))): s["searched_on"] for s in searched}
    for iso3, key in looked:
        cells[iso3][key]  # creates the cell, so a fruitless search shows as T0

    recognised = recognition.by_country(rows("recognition.csv"), countries, sources)
    published = reasons.by_country(rows("reasons.csv"), set(countries), sources)
    out = {}
    for iso3, name in countries.items():
        c: dict = {"name": name, "region": region[iso3], "regulatory": [
            {k: r[k] for k in ("status", "authority", "scope", "listed", "note", "source_id")}
            for r in regulatory if r["iso3"] == iso3]}
        for key, snap in refreshed.items():
            if snap and iso3 in snap["countries"]:
                c[key] = snap["countries"][iso3]
        if "trials" in c:
            c["activity"] = activity(c["trials"], tax["activity_bands"])
            if name_there := refreshed["trials"].get("names", {}).get(iso3):
                c["registry_name"] = name_there  # only for links to the registry's search
        if iso3 in cells:
            c["cells"] = {}
            for key, items in sorted(cells[iso3].items()):
                cell = score(items, (iso3, key) in looked, today, tax["shelf_life_months"])
                cell["evidence"] = [{k: e[k] for k in ("summary", "source_id", "record_url", "record_date", "evidence_class", "reviewed_on")}
                                    | {"lapsed": lapsed(e, today, tax["shelf_life_months"])}
                                    | ({"years": study_years(e)} if e["dimension"] == "treatment" and PAPER.match(e["record_url"]) else {}) for e in items]
                if items and all(e["source_id"] in SHARED for e in items):
                    cell["shared"] = True  # says nothing particular to this country, so the table does not count it
                cell |= outline(items)
                if (iso3, key) in looked:
                    cell["searched_on"] = looked[iso3, key]
                c["cells"][key] = cell
        if trade and iso3 in trade["countries"]:
            c["trade"] = trade["countries"][iso3]  # beside the evidence, never in it
            c["reliance"] = insight.reliance(iso3, trade, tax["profile_rules"])
        if iso3 in national:
            c["approvals"] = national[iso3]["countries"][iso3] | {k: national[iso3][k] for k in ("source_id", "regulator", "inferred", "stated_use") if k in national[iso3]}
        if iso3 in interim:
            c["transitional"] = interim[iso3]
        if iso3 in published:
            c["reasons"] = published[iso3]
        c["recognition"] = recognised[iso3]
        c["coverage"] = coverage(c, tax["coverage_min_trials"], tax["overview"]["started_trials"])
        out[iso3] = c

    for iso3, found in insight.dependents(out, tax["profile_rules"]["reliance_half"]).items():
        if iso3 in out:
            out[iso3]["dependents"] = found

    moves = bands.load()["moves"]
    automated = {k for k, s in sources.items() if s["refresh_mode"] == "monthly automated"} | READ_WHOLE
    avg = insight.average(out)
    years = (refreshed["trends"] or {}).get("years", [])
    typ = insight.typical(out, tax["profile_rules"] | {"min_trials": tax["coverage_min_trials"]})
    ema = (snapshots.get("ema") or {"countries": {}})["countries"]
    usual = insight.official(out, tax)
    for iso3, c in out.items():
        banded = [overview.band(iso3, x, tax["overview"], tax["coverage_min_trials"]) for x in (c, evenly_gathered(c, automated, today, tax["shelf_life_months"]))]
        c["overview"] = overview.rests_on_searching(*banded)
        if moved := next((m for m in moves if m["iso3"] == iso3), None):  # the newest one; only while the band is still the one it led to
            if moved["to"] == c["overview"]["band"]:
                c["overview"]["moved"] = moved
        c["profile"] = insight.profile(c, avg, tax, ema.get(iso3), years, typ)
        c["conclusion"] = insight.conclusion(c, c["profile"], trade, tax, years, countries | (trade or {}).get("other_places", {}), (refreshed["trends"] or {}).get("world"), usual)

    as_of = {r["source_id"]: r["data_as_of"] for r in [*regulatory, *rows("recognition.csv")]}
    as_of |= {r["source_id"]: r["data_as_of"] for r in listed_interim if interim}
    as_of |= {s["source_id"]: s["data_as_of"] for s in snapshots.values() if s}
    if trade:
        as_of[trade["source_id"]] = trade["data_as_of"]
    for e in evidence:
        as_of[e["source_id"]] = max(as_of.get(e["source_id"], ""), e["record_date"]) or "undated"
    for r in (r for found in published.values() for r in found):
        as_of[r["source_id"]] = max(as_of.get(r["source_id"], ""), r["record_date"])
    # Lists of licence holders age quickly, so one is dropped a year after its date.
    licensed = [r for r in rows("licensed_makers.csv") if not lapsed({**r, "evidence_class": "announcement"}, today, tax["shelf_life_months"])]
    for r in licensed:
        as_of[r["source_id"]] = max(as_of.get(r["source_id"], ""), r["record_date"])
    # Makers in single records last as long as the same record would as evidence.
    hand = [r for r in rows("makers.csv") if not lapsed(r, today, tax["shelf_life_months"])]
    for r in hand:
        as_of[r["source_id"]] = max(as_of.get(r["source_id"], ""), r["record_date"])
    records = [*maker_records(), *companies.licensed_records(licensed, tax, set(countries), sources), *companies.hand_records(hand, tax, set(countries), sources)]
    shown = companies.spellings((r[1] for r in records), companies.Names(rows("company_names.csv")))
    makers = companies.by_country(records, shown)
    naming = {k: snapshots[k] for k in ("ema_sites", "us_labels") if snapshots.get(k)}
    if (path := REFRESHED / "who_makers.json").exists():
        naming["who_makers"] = json.loads(path.read_text(encoding="utf-8"))
    listed = medicines.ema_products(snapshots.get("ema") or {})
    called = medicines.Names(rows("medicine_names.csv"))
    made = medicines.by_medicine(medicines.named(naming, listed), called, shown, countries, listed)
    products = medicines.authorised(naming.get("ema_sites") or {}, listed, called)
    medicines.add_eu(made, products)
    medicines.add_shortages(made, [snapshots[k] for k in SNAPSHOTS if k.startswith("shortages_") and snapshots[k]], called)
    for iso3, found in companies.stated_capacity(rows("capacity.csv"), tax, set(countries), sources).items():
        in_date = [r for r in found if not lapsed({**r, "evidence_class": "proxy"}, today, tax["shelf_life_months"])]
        if in_date:
            out[iso3]["capacity"] = in_date
    named: dict[str, list[str]] = defaultdict(list)
    for iso3, found in makers.items():
        out[iso3]["companies"] = found
        for x in found:
            named[x["name"]].append(iso3)

    return {
        "built_at": now(),
        "taxonomy": tax,
        "changes": sorted(rows("changes.csv"), key=lambda r: r["date"], reverse=True),  # newest first, whichever file each is in
        "sources": {k: {"name": v["name"], "url": v["url"], "cadence": v["cadence"], "data_as_of": as_of.get(k, "")}
                    for k, v in sources.items() if v["status"] == "live"},
        "shortage_lists": [snapshots[k]["source_id"] for k in SNAPSHOTS if k.startswith("shortages_") and snapshots[k]],
        "burden": burden(out, tax["coverage_min_trials"]) if refreshed["who_deaths"] else [],
        "scans": {"sources": scans(), "not_covered": {"openfda_labels": sorted(fda_labels.SKIP)}},
        "average": avg,
        "typical": typ,
        "spread": insight.spread(out, tax["profile_rules"] | {"min_trials": tax["coverage_min_trials"]}),
        "trend_years": years,
        "trial_registers": (refreshed["published_trials"] or {}).get("registers", {}),
        "umin_years": (refreshed["umin"] or {}).get("years", []),
        "anzctr_years": (refreshed["anzctr"] or {}).get("years", []),
        "patent_years": (refreshed["patents"] or {}).get("years", []),
        "band_moves": moves,
        "trade": trade and {k: trade[k] for k in ("years", "released", "other_places")},
        "highlights": insight.highlights(out, avg, tax, years, modalities.findings(refreshed["trends"], trade, out, tax)),
        "countries": out,
        "medicines": made,
        # Shared look-ups by name, each published as index/NAME.json. The trial tag rules also let the search box place a product or disease.
        "indexes": {"topics": {f"{dimension}/{k}": v["match"] for dimension, group in (("modality", "modalities"), ("treatment", "areas"))
                               for k, v in tax[group].items() if v.get("match")},
                    "companies": dict(sorted(named.items())),
                    "medicines": {name: [len(m["made"]), *m["also"], *m["brands"]] for name, m in made.items()},  # how many countries, then its other names
                    "modalities": modalities.analyse(out, refreshed["trends"], trade, tax, products),
                    "products": medicines.places(products, list(tax["modalities"]))},
    }


if __name__ == "__main__":
    atlas = build(date.today())
    for group in ("modalities", "areas"):
        for v in atlas["taxonomy"][group].values():
            v["tracked"] = bool(v.pop("match", None))
            v.pop("papers", None)
    for folder in ("country", "index", "company", "medicine"):  # all generated, so a country or look-up that has gone leaves nothing behind
        for old in (OUT / folder).glob("*.json"):
            old.unlink()
    written = files(atlas)
    for name, content in written.items():
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    download.write(atlas, {r["source_id"]: r["terms_note"] for r in rows("sources.csv")}, OUT / "download" / "biocapability-atlas.zip")
    print(f"atlas.json: {len(atlas['countries'])} countries, {(OUT / 'atlas.json').stat().st_size // 1024} KB; {len(written) - 1} other files")
