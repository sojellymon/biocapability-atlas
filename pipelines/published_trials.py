"""Europe PMC: medicine trials published in the last 24 months that are registered somewhere other than ClinicalTrials.gov.

China, India, Iran, Japan and others run registers of their own. Most cannot be read by a script, but a published trial prints
its registration number in the abstract. This counts those numbers, each once, by country. It adds to ClinicalTrials.gov, and never
enters a band, rate or tier: publishing takes years, many trials are never published, and journals in some languages are not covered.

A paper counts when its abstract gives one number from a register below and none from ClinicalTrials.gov, when it reads as a trial, and
when its title names a medicine. The words that name medicines are learnt on each run from ClinicalTrials.gov, where sponsors say
what kind of thing they test. Numbers that turn out to be on ClinicalTrials.gov after all are dropped.

    python pipelines/published_trials.py
"""
from __future__ import annotations

import html
import re
import time
import urllib.parse
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from common import country_lookup, get_json, matcher, now, save_refreshed, taxonomy
from ctgov import BASE, MEDICINES
from openalex import window

URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
LATEST = 10

# name, search words, number, and the country whose trials it holds. Registers that take trials from anywhere have no country.
REGISTERS = {
    "chictr": ("Chinese Clinical Trial Registry", "ChiCTR*", r"ChiCTR[- ]?(?:[A-Z]{2,4}[- ]?)?\d{8,10}", "CHN"),
    "itmctr": ("International Traditional Medicine Clinical Trial Registry", "ITMCTR*", r"ITMCTR\d{8,10}", "CHN"),
    "ctri": ("Clinical Trials Registry - India", "CTRI*", r"CTRI/?\s?20\d\d/\d\d\d?/\d{6}", "IND"),
    "jrct": ("Japan Registry of Clinical Trials", "jRCT*", r"jRCT[a-z]?\d{9,10}", "JPN"),
    "umin": ("UMIN Clinical Trials Registry", "UMIN0*", r"UMIN0\d{8}", "JPN"),
    "irct": ("Iranian Registry of Clinical Trials", "IRCT*", r"IRCT\d{8,}N\d+", "IRN"),
    "cris": ("Clinical Research Information Service (South Korea)", "KCT0*", r"KCT\d{7}", "KOR"),
    "tctr": ("Thai Clinical Trials Registry", "TCTR*", r"TCTR\d{11}", "THA"),
    "rebec": ("Brazilian Clinical Trials Registry", "RBR", r"RBR-\s?[0-9a-z]{6,8}", "BRA"),
    "slctr": ("Sri Lanka Clinical Trials Registry", "SLCTR*", r"SLCTR/\d{4}/\d{3}", "LKA"),
    "lbctr": ("Lebanon Clinical Trials Registry", "LBCTR*", r"LBCTR\d{10}", "LBN"),
    "anzctr": ("Australian New Zealand Clinical Trials Registry", "ACTRN*", r"ACTRN\d{14}", ""),
    "pactr": ("Pan African Clinical Trials Registry", "PACTR*", r"PACTR\d{15}", ""),
    "isrctn": ("ISRCTN registry", "ISRCTN*", r"ISRCTN\s?\d{8}", ""),
    "drks": ("German Clinical Trials Register", "DRKS*", r"DRKS\s?\d{8}", ""),
}
NCT = re.compile(r"NCT\s?0\d{7}", re.I)
TRIAL = re.compile(r"randomi[sz]|\bphase (i|1|2|3|4)|open-label|single-arm|placebo|double-blind|dose-escalation|clinical trial|controlled trial", re.I)
NOT_TRIAL = re.compile(r"systematic review|meta-analy|retrospective|cross-sectional|cohort study|observational|case report|case-control|survey|qualitative|registry study|mendelian"
                       r"|guideline|consensus|real-world|cost-effect|validation|questionnaire|economic", re.I)
WORD = re.compile(r"[a-z][a-z0-9-]{3,}")
MARKER = re.compile(r"cd\d+")  # a cell marker, often only measured
# Common in the names of medicines, but on their own they can describe the patient, the disease or the design.
VAGUE = set("""androgen angiotensin anesthetics antibody antidepressants antigens antitumor anti-tumor antiviral armed bivalent blockers boluses braf candidate cells checkpoint chemo chemotherapy chimeric chop clonal co-administered
co-administration cohorts concentrates conjugate coronavirus danish dentifrice doses dopamine double-blind dropping embryonic encephalitis endocrine engineered enteric erythropoiesis escherichia estrogen fixed-dose
folate her2-positive herpes heterologous homologous immunosuppressive influenza inhibitor inhibitors intravenously iodinated iran killer kinase leukocyte-poor licensed lymphocytes metabolically metronomic micronized
modulator molecule monotherapy mtor multiple-dose mycobacterium naive norovirus off-label omicron once-daily orally orbitofrontal papillomavirus pasteur peritonitis pill pills platinum platinum-based previously
progenitor quadrivalent quadruple rabbit receptor relapsed reuptake seasonal serotonin sichuan signaling simplex single-agent smoked squamous syncytial t-cell t-cells tablet toxin transporter treg ukraine valent vero virus zoster""".split())


def search(words: str, start: str, end: str) -> Iterator[dict]:
    params = {"query": f"ABSTRACT:{words} AND FIRST_PDATE:[{start} TO {end}]", "format": "json", "resultType": "core", "pageSize": "500", "cursorMark": "*"}
    got = 0
    while True:
        page = get_json(f"{URL}?{urllib.parse.urlencode(params)}")
        found = page["resultList"]["result"]
        yield from found
        got += len(found)
        if got >= page["hitCount"]:
            return
        if not found or page.get("nextCursorMark") in (None, params["cursorMark"]):
            raise SystemExit(f"published_trials: {got} of {page['hitCount']} papers returned for {words}; keeping the previous snapshot")
        params["cursorMark"] = page["nextCursorMark"]


def interventions(span: tuple[str, str]) -> list[dict]:
    params = {"filter.advanced": f"AREA[StudyType]INTERVENTIONAL AND AREA[StudyFirstSubmitDate]RANGE[{span[0]},{span[1]}]", "fields": "InterventionName|InterventionType", "pageSize": "1000"}
    out = []
    while True:
        page = get_json(f"{BASE}/studies?{urllib.parse.urlencode(params)}")
        out += [i for s in page.get("studies", []) for i in s.get("protocolSection", {}).get("armsInterventionsModule", {}).get("interventions", [])]
        if not page.get("nextPageToken"):
            return out
        params["pageToken"] = page["nextPageToken"]


def medicine_words(named: Iterable[dict]) -> set[str]:
    """Words that, in at least four names and 85% of the names they appear in, belong to a drug or biologic."""
    yes, no = Counter(), Counter()
    for i in named:
        (yes if i.get("type") in MEDICINES else no).update(set(WORD.findall(i.get("name", "").lower())))
    return {w for w, n in yes.items() if n >= 4 and n / (n + no[w]) >= 0.85 and not MARKER.fullmatch(w)} - VAGUE


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html.unescape(text or ""))).strip()


def author_countries(paper: dict, lookup: dict[str, str]) -> set[str]:
    """Countries that end an author's address. Addresses that end in anything else are skipped."""
    out = set()
    for a in paper.get("authorList", {}).get("author", []):
        for x in a.get("authorAffiliationDetailsList", {}).get("authorAffiliation", []):
            text = re.sub(r"(electronic address|e-?mail)\s*:.*$|\S+@\S+", "", plain(x.get("affiliation", "")), flags=re.I)
            last = re.sub(r"^p\.? ?r\.? ", "", text.strip(" .;").split(",")[-1].strip(" .;").lower())
            if last in lookup:
                out.add(lookup[last])
    return out


def place(home: str, authors: set[str], titles: str, names: dict[str, re.Pattern[str]]) -> str:
    """One country, or nothing. A national register's own country if an author is there; else the one country the title names, or the only one authors give."""
    if home and (home in authors or not authors):
        return home
    told = {iso3 for iso3, rx in names.items() if rx.search(titles)}
    found = told if len(told) == 1 else authors
    return next(iter(found)) if len(found) == 1 else ""


def read(papers: Iterable[tuple[str, dict]], words: set[str]) -> dict[str, dict]:
    """Medicine trials by registration number, each with the papers that report it."""
    out: dict[str, dict] = {}
    for register, p in papers:
        title, text = plain(p.get("title", "")), plain(p.get("abstractText", ""))
        ids = {re.sub(r"\s", "", i.upper()) for i in re.findall(REGISTERS[register][2], text, re.I)}
        # Two numbers mean two trials, or a review. Neither says which one the title is about.
        if len(ids) != 1 or NCT.search(text) or NOT_TRIAL.search(title) or not TRIAL.search(f"{title} {text}"):
            continue
        if not words & set(WORD.findall(title.lower())):
            continue
        out.setdefault(ids.pop(), {"register": register, "papers": []})["papers"].append(p | {"title": title})
    return out


def also_there(ids: list[str]) -> set[str]:
    """Numbers that a ClinicalTrials.gov record gives as its second number."""
    params = {"query.id": " OR ".join(f'"{i}"' for i in ids), "fields": "NCTId|SecondaryId|OrgStudyId", "pageSize": "1000"}
    given = " ".join(str(s["protocolSection"].get("identificationModule", {})) for s in get_json(f"{BASE}/studies?{urllib.parse.urlencode(params)}").get("studies", [])).upper()
    return {i for i in ids if i in given}


def link(p: dict) -> str:
    return f"https://doi.org/{p['doi']}" if p.get("doi") else f"https://europepmc.org/article/{p['source']}/{p['id']}"


def tally(trials: dict[str, dict], lookup: dict[str, str], names: dict[str, re.Pattern[str]], tax: dict) -> dict[str, dict]:
    modalities, areas = matcher(tax["modalities"]), matcher(tax["areas"])
    out: dict[str, dict] = {}
    for number, t in trials.items():
        papers = sorted(t["papers"], key=lambda p: (p["firstPublicationDate"], p["id"]), reverse=True)
        titles = " | ".join(p["title"] for p in papers)
        iso3 = place(REGISTERS[t["register"]][3], set().union(*(author_countries(p, lookup) for p in papers)), titles, names)
        if not iso3:
            continue
        c = out.setdefault(iso3, {"total": 0, "register": Counter(), "area": Counter(), "modality": Counter(), "latest": []})
        c["total"] += 1
        c["register"][t["register"]] += 1
        c["area"].update(k for k, rx in areas.items() if rx.search(titles))
        c["modality"].update(k for k, rx in modalities.items() if rx.search(titles))
        c["latest"].append({"id": number, "title": papers[0]["title"].rstrip("."), "url": link(papers[0]), "date": papers[0]["firstPublicationDate"]})
    for c in out.values():
        c["latest"] = sorted(c["latest"], key=lambda x: (x["date"], x["id"]), reverse=True)[:LATEST]
    return out


def months(start: str, end: str, step: int) -> list[tuple[str, str]]:
    """The period cut into spans of a few months, so that they can be read side by side."""
    firsts = [date(y, m, 1) for y in range(int(start[:4]), int(end[:4]) + 1) for m in range(1, 13, step)]
    cuts = [start, *(d.isoformat() for d in firsts if start < d.isoformat() <= end)]
    return [(a, (date.fromisoformat(b) - timedelta(1)).isoformat() if b else end) for a, b in zip(cuts, [*cuts[1:], ""])]


def main() -> None:
    start, end = window(date.today())
    tax = taxonomy()
    lookup = country_lookup() | {"uk": "GBR", "england": "GBR", "scotland": "GBR", "wales": "GBR", "northern ireland": "GBR", "usa": "USA", "korea": "KOR", "brasil": "BRA", "united republic of tanzania": "TZA"}
    # Short or shared names would match ordinary words, states or other places.
    names = {iso3: re.compile(rf"\b{re.escape(name)}\b", re.I) for name, iso3 in country_lookup().items() if len(name) > 3 and iso3 not in ("GEO", "JEY", "GIN", "TCD")}
    with ThreadPoolExecutor(4) as pool:
        words = medicine_words(i for got in pool.map(interventions, months(f"{int(end[:4]) - 5}-01-01", end, 3)) for i in got)
        jobs = [(r, *span) for r in REGISTERS for span in months(start, end, 6)]
        papers = [(job[0], p) for job, got in zip(jobs, pool.map(lambda j: list(search(REGISTERS[j[0]][1], *j[1:])), jobs)) for p in got]
        trials = read(papers, words)
        ids = sorted(trials)
        there = set().union(*pool.map(also_there, [ids[i:i + 40] for i in range(0, len(ids), 40)]))
    countries = tally({k: t for k, t in trials.items() if k not in there}, lookup, names, tax)
    print(f"published_trials: {len(papers)} papers, {len(trials)} medicine trials, {len(there)} also on ClinicalTrials.gov, {sum(c['total'] for c in countries.values())} placed")
    save_refreshed("published_trials.json", {"source_id": "epmc_trials", "data_as_of": end, "from": start, "retrieved_at": now(), "registers": {k: v[0] for k, v in REGISTERS.items()}, "countries": countries},
                   size=lambda cs: sum(c["total"] for c in cs.values()))


if __name__ == "__main__":
    main()
