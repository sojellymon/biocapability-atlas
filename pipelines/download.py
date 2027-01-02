"""Write the data download: spreadsheets of what the site shows, with a README and the terms of each source.

Columns are listed one by one, so data newly set on a country is not given away until someone adds it here.
"""
from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

LICENCE = "CC BY-NC 4.0"
LICENCE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
ETALAB = "https://www.data.gouv.fr/pages/legal/licences/etalab-2-0"
SITE = "https://sojellymon.github.io/biocapability-atlas/"

# WHO's dataset terms (clause 5) bar passing the data on to others, and do not clearly cover its prequalification lists.
# Its lists of regulators state no licence. WHO's website notice covers extracts "for research or private study", not whole lists passed on.
# The site cites these figures; the download leaves them out and says so.
WHO_HELD = {"who_uhc", "who_ncd", "who_stats", "who_deaths", "who_pq", "who_pir", "who_wla", "who_ml", "who_twla"}
# Sources whose terms are missing, unconfirmed or unclear on passing records on, or which bar republishing. Read from `terms_note`.
UNCLEAR = {
    # Regulators, ministries, health services and other official or research bodies
    "cchen", "cgtc_gmp", "chai_rvmc", "cofepris", "eda_licensing", "equinet", "fda_ghana", "rwanda_fda", "hse_nccp", "moph_lbn", "nhse_cart",
    "nmrc_hematology", "ohri", "who_emro", "who_opt",
    "akppm", "almbih", "cmf_tn", "vvkt", "amdm", "gov_uz", "tkm_gov", "ugd_eprints",
    "aben_bol", "minsa_pan",
    "bfa_sante", "unido", "waho", "who_afro",
    "dtu_hevesy", "pmda",
    "nafdac_greenbook", "paho", "thai_red_cross",
    # News sites and companies
    "ada_derana", "beninwebtv", "business_in_cameroon", "el_peruano", "financial_afrik", "gulf_news", "gulf_times", "jw_therapeutics",
    "kuwait_times", "lusaka_times", "manila_bulletin", "marcopolis", "morocco_world_news", "myanmar_itv", "namibian", "news_of_bahrain",
    "pharmvestnik", "phnom_penh_post", "ratopati", "square_pharma", "times_of_oman", "vientiane_times",
    "bidc_batch", "ctis", "umin", "anzctr", "hkpc", "kedrion", "parp_pol", "oecd_health", "oecd_industry", "oecd_patents",
    "jamaica_observer", "tt_parliament",
    "pudong_gov", "qazinform", "rtvi",
    "ahora_eg", "eswatini_moh", "frontpage_africa", "la_nation_dj", "mcspa", "moh_mauritius", "ndjoni_sango", "o_democrata_gb",
    "togo_post",
    "eleven_myanmar", "nbc_png", "pun_hlaing", "the_national_png", "who_timorleste",
    "alkaloid", "bm_ge", "ca_light", "caliber_az", "cyprus_mail", "eciks", "icosagen", "kg24", "moldpres", "uzdaily",
    "eju_tv", "eldinero_do", "la_prensa_hn", "le_nouvelliste", "north38", "pajhwok", "revista_mercado",
    "allafrica", "bw_dailynews", "dawan_africa", "gabon_media_time", "lexpress_mg", "republic_togo", "sidwaya", "sudan_tribune",
    "aacr", "asiae", "bernama", "biospectrum_asia", "pharma_manufacturing", "prnewswire", "springer_closed", "wiley_closed",
    "ansn_br", "daily_mirror_lk", "gub_uy", "rri_id",
    "annahar", "enca", "expreso_pe", "giz", "nafdac_gmp", "spyur", "vreme", "wuxi_xdc",
    "beone", "biospectrum_india", "bioprocess_intl", "china_daily", "dd_india", "sedaily", "syngene", "wuxi_apptec", "meduni_wien", "veripalvelu", "ust_is", "polypeptide", "bia_uk", "atomvie", "eurogentec", "sylentis", "hfocus", "nation_thailand", "lexpress_mu", "jrmp_kor", "sana_sy", "jnm", "drap_clb", "ahri_et", "carthage_magazine", "primicias", "kutrrh", "minsalud_col", "pakistan_connect",
    # Journals with no open licence found, or a conflicting one
    "ajtmh", "gabi", "health_physics", "intqhc", "jopp", "mjpms",
}
HELD_BACK = WHO_HELD | UNCLEAR


def held_back(terms: dict[str, str]) -> set[str]:
    """Sources kept out of the download: the lists above, and any whose terms note says it states no reuse terms."""
    return HELD_BACK | {k for k, note in terms.items() if "no reuse terms found" in note.lower()}

README = """BioCapability Atlas: data download
Built {built}

WHAT THIS IS
Public evidence of each country's pharma and biotech capability, at country level.
It shows evidence, not capability itself. A missing entry means nobody has recorded
evidence here, not that a country lacks the capability. Most records have not been
checked by a person.

FILES
countries.csv  One row per country or territory: overview band, whether it is provisional or borderline, open
               drug and biologic trials, US-registered sites, research articles (last 24 months).
               An empty number means the source gives none.
entries.csv    One row per country, topic and stage (or question) that has a record or a
               logged search, with its grade. Anything not listed is "Not assessed".
evidence.csv   The records behind the grades, each with a link and a date. For a study the date is
               when it was published; the study years are those its summary states, if any.
trade.csv      Pharma imports and exports, by product group. "All partners" rows give the total
               for each year. Named partners are the ten largest in the latest year only.
               Values are in thousands of US dollars, not adjusted for inflation. Empty
               tonnes mean too little of the trade has a known weight. A country with no
               rows has no data in the source, which is not a finding of no trade.
sources.csv    Every source used here, its date, and our reading of its terms.
Files are UTF-8, with commas between columns.

READ WITH CARE
- Trials show research activity. They are never evidence of manufacturing or treatment.
- Approved, available and deliverable are separate questions.
- An article on two modalities is counted under both in research_articles.
- US registration names no modality and is not approval by the FDA.
- Trade shows goods crossing a border, not where they were made. Exports can include
  goods made elsewhere and passed through. Tonnes are not doses. It feeds no grade or band.
- shared_eu_eea = yes marks EU-wide approvals, which are the same for 30 countries.
- US approvals count active ingredients and EU ones count products, so do not compare
  the totals. US vaccines, and cell and gene therapies, are records of their own, and
  some therapies are counted in both.
- Bands are broad groups. Countries inside a band are in no order.

TRADE GROUPS (customs codes, and what they hold)
{groups}

LEFT OUT
As we read them, WHO's terms do not let us pass on its datasets. Its service coverage
index, its survey of treatment availability, its routine treatment statistics, its
prequalification counts and its inspection reports are on the site but not here. Its lists of regulators are left out
too, because its website notice does not clearly cover passing on whole lists. The bands
take them into account. Records from some other sources are left out because their terms
do not clearly let us pass them on. In entries.csv, records_left_out counts the records
behind a grade that are missing from evidence.csv for these reasons. Get them from the
source:
{held}

LICENCE
The atlas's own work (grades, bands, summaries, selection and arrangement) is under
{licence}: {licence_url}
Reuse it with credit, for non-commercial purposes, and say if you changed it.
Suggested credit: BioCapability Atlas, {site}, data of {day}.

This licence does not cover the sources. Facts and figures taken from them stay under
each source's own terms, summarised in sources.csv. Our reading is not legal advice.
- Trial counts come from ClinicalTrials.gov. We counted and tagged the trials; the
  registry's own data is unchanged. Its processed date is in sources.csv.
- US site counts come from the FDA's establishment registration file and are not under
  the non-commercial licence.
- Trade figures come from BACI, CEPII's trade database (release of {released}), under the
  Etalab Open Licence 2.0: {etalab}
  Credit CEPII: {baci}
  We added up its product codes into groups and kept the largest partners. These figures
  are not under the non-commercial licence.
- No source endorses this atlas.
"""


def yes(x: object) -> str:
    return "yes" if x else ""


def trade_rows(atlas: dict) -> list[list]:
    """Totals for every year, and the named partners in the latest one. Countries are in name order, never by value."""
    out = [["iso3", "country", "product_group", "direction", "year", "partner_iso3", "partner", "value_usd_thousands", "tonnes"]]
    if not atlas.get("trade"):
        return out
    groups, other = atlas["taxonomy"]["trade_groups"], atlas["trade"]["other_places"]
    latest = atlas["trade"]["years"][-1]

    def row(where: list, year: str, iso3: str, partner: str, t: dict) -> list:
        return [*where, year, iso3, partner, t["value"], "" if t["tonnes"] is None else t["tonnes"]]

    for iso3, c in sorted(atlas["countries"].items(), key=lambda x: x[1]["name"]):
        for group, ways in c.get("trade", {}).items():
            for way, flow in ways.items():
                where = [iso3, c["name"], groups[group]["label"], way]
                out += [row(where, year, "", "All partners", t) for year, t in flow["years"].items()]
                for p in flow.get("partners", []):
                    known = atlas["countries"].get(p["iso3"])
                    out.append(row(where, latest, p["iso3"] if known else "", known["name"] if known else other.get(p["iso3"], p["iso3"]), p))
    return out


def tables(atlas: dict, terms: dict[str, str]) -> dict[str, list[list]]:
    """Every sheet, by file name, with its header first."""
    tax, sources = atlas["taxonomy"], atlas["sources"]
    named = {"modality": (tax["modalities"], tax["modality_axes"]), "treatment": (tax["areas"], tax["treatment_axes"])}
    countries = [["iso3", "country", "region", "overview_band", "band_is_provisional", "band_is_borderline",
                  "open_trials", "us_registered_sites", "research_articles"]]
    entries = [["iso3", "country", "dimension", "topic", "stage_or_question", "grade", "confidence", "records",
                "records_left_out", "shared_eu_eea", "searched_on"]]
    evidence = [["iso3", "country", "dimension", "topic", "stage_or_question", "kind_of_record", "summary", "source_id", "source",
                 "link", "record_date", "study_first_year", "study_last_year", "past_shelf_life", "checked_by_owner_on", "shared_eu_eea"]]
    held = held_back(terms)
    used = {"ctgov", "fda_decrs", "openalex"} | ({"baci"} if atlas.get("trade") else set())
    for iso3, c in sorted(atlas["countries"].items(), key=lambda x: x[1]["name"]):
        band = c["overview"]["band"]
        countries.append([
            iso3, c["name"], c["region"], "Not enough evidence" if band is None else tax["overview"]["bands"][band], yes(c["overview"].get("provisional")), yes(c["overview"].get("borderline")),
            c.get("trials", {}).get("total", ""), c.get("decrs", {}).get("sites", ""),
            sum(c["openalex"]["modality"].values()) if "openalex" in c else "",
        ])
        for key, cell in c.get("cells", {}).items():
            dimension, item, axis = key.split("/")
            things, axes = named[dimension]
            where = [iso3, c["name"], dimension, things[item]["label"], axes[axis]]
            kept = [e for e in cell["evidence"] if e["source_id"] not in held]
            entries.append([*where, tax["tiers"][cell["tier"]]["label"], cell["confidence"] or "", len(cell["evidence"]),
                            len(cell["evidence"]) - len(kept), yes(cell.get("shared")), cell.get("searched_on", "")])
            for e in kept:
                used.add(e["source_id"])
                evidence.append([*where, e["evidence_class"], e["summary"], e["source_id"], sources[e["source_id"]]["name"], e["record_url"],
                                 e["record_date"], *[y or "" for y in e.get("years") or ("", "")], yes(e["lapsed"]), e["reviewed_on"], yes(cell.get("shared"))])
    listed = [["source_id", "source", "link", "data_as_of", "terms_as_we_read_them"]]
    listed += [[k, sources[k]["name"], sources[k]["url"], sources[k]["data_as_of"], terms[k]] for k in sorted(used)]
    return {"countries.csv": countries, "entries.csv": entries, "evidence.csv": evidence, "trade.csv": trade_rows(atlas), "sources.csv": listed}


def write(atlas: dict, terms: dict[str, str], path: Path) -> None:
    held = "\n".join(f"- {atlas['sources'][k]['name']}: {atlas['sources'][k]['url']}" for k in sorted(held_back(terms)) if k in atlas["sources"])
    groups = "\n".join(f"- {g['label']} ({', '.join(g['codes'])}): {g['note']}" for g in atlas["taxonomy"]["trade_groups"].values())
    day = atlas["built_at"][:10]
    text = README.format(built=day, day=day, groups=groups, held=held, licence=LICENCE, licence_url=LICENCE_URL, site=SITE,
                         etalab=ETALAB, baci=atlas["sources"]["baci"]["url"], released=(atlas.get("trade") or {}).get("released", "unknown date"))
    path.parent.mkdir(parents=True, exist_ok=True)
    stamp = tuple(int(x) for x in day.split("-")) + (0, 0, 0)  # a fixed time, so the same data gives the same file
    with zipfile.ZipFile(path, "w") as z:
        def add(name: str, content: str) -> None:
            info = zipfile.ZipInfo(f"biocapability-atlas/{name}", stamp)
            info.external_attr = 0o644 << 16
            z.writestr(info, content.encode("utf-8-sig"), zipfile.ZIP_DEFLATED)  # the mark at the start lets Excel read accents
        add("README.txt", text.replace("\n", "\r\n"))
        for name, sheet in tables(atlas, terms).items():
            f = io.StringIO(newline="")
            csv.writer(f).writerows(sheet)
            add(name, f.getvalue())
