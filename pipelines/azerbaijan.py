"""Azerbaijan's State Register of Medicines: where the medicines sold there are made, and what is approved.

The register lists every registered medicine with its makers and their countries, imports included. It never says which
step a maker does, so a medicine counts only when one firm is listed, and every manufacturing record is a proxy. That
firm's name is kept with its medicines; register_names.py makes it ready to show.
"""
from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterable, Iterator
from datetime import datetime

from common import fetch, now, save_refreshed
from kinds import codes, kinds, medicine, summarise
from register_names import clean, gather

PAGE = "https://opendata.az/@azerbaycan-respublikasinin-sehiyye-nazirliyi/derman-vasitelerinin-dovlet-reyestri"
FILE = "https://admin.opendata.az/dataset/5502efca-092b-4d5a-99bd-4b1ea316ed85/resource/7e57bfd3-953b-455a-9022-3345fb7426b7/download/derman_vasitelerinin_dovlet_reyestri.csv"
NAME, FORM, MAKER, CODE, KIND, SINCE = "BPA", "Buraxılış forması və qablaşdırma", "İstehsalçı firma", "ATC", "Dərmanın tipi", "Qeydiyyat vəsiqəsinin verilmə tarixi"
COUNTRIES = {
    "ALB": "albaniya", "ARE": "birləşmiş ərəb əmirlikləri", "ARG": "argentina", "AUS": "avstraliya", "AUT": "avstriya", "AZE": "azərbaycan", "BEL": "belçika", "BGD": "banqladeş", "BGR": "bolqarıstan|bolqaristan",
    "BIH": "bosniya və herseqovina", "BLR": "belarus", "BRA": "braziliya", "CAN": "kanada", "CHE": "isveçrə", "CHL": "çili", "CHN": "çin|çin xalq", "COL": "kolumbiya", "CYP": "kipr|kipr (avropa)", "CZE": "çex", "DEU": "almaniya",
    "DNK": "danimarka", "EGY": "misir", "ESP": "ispaniya", "EST": "estoniya", "FIN": "finlandiya", "FRA": "fransa", "GBR": "birləşmiş krallıq", "GEO": "gürcüstan", "GRC": "yunanıstan", "HRV": "xorvatiya", "HUN": "macarıstan",
    "IDN": "indoneziya", "IND": "hindistan", "IRL": "irlandiya", "IRN": "iran (islam respublikası)|iran", "ISR": "israil", "ITA": "italiya", "JOR": "iordaniya", "JPN": "yaponiya", "KAZ": "qazaxıstan", "KOR": "koreya", "LVA": "latviya",
    "MCO": "monako", "MDA": "moldova", "MKD": "şimali makedoniya", "MLT": "malta", "MNE": "monteneqro", "MYS": "malayziya", "NLD": "niderland", "NOR": "norveç", "OMN": "oman|oman sultanlığı", "PAK": "pakistan", "POL": "polşa",
    "PRI": "puerto-riko (abş)|puerto riko (abş)", "PRT": "portuqaliya", "PRY": "paraqvay", "PSE": "fələstin", "ROU": "rumıniya", "RUS": "rusiya federasiyası", "SGP": "sinqapur", "SRB": "serbiya", "SVK": "slovakiya|slovak", "SVN": "sloveniya",
    "SWE": "isveç", "THA": "tailand|tayland", "TKM": "türkmənistan", "TUR": "türkiyə", "UKR": "ukrayna", "URY": "uruqvay", "USA": "abş|amerika birləşmiş ştatları", "UZB": "özbəkistan", "VNM": "vyetnam",
}
PLACES = {name: iso3 for iso3, names in COUNTRIES.items() for name in names.split("|")}
INJECTED = re.compile(r"in[yj]eksi|infuzi|venadaxili|əzələdaxili")
SOLVENT = re.compile(r"^(?:water|sterile water|solvent)\b")
LOOSE = re.compile(r"\b(?:each|one|powder|lyophili[sz]ed|contains?|dose|solution|extract|content)\b")  # the cell opens with a phrase, not a name


def lower(text: str | None) -> str:
    """Azerbaijani capital İ is a dotted i; Python would leave the dot behind as a separate mark."""
    return " ".join((text or "").replace("İ", "i").lower().split())


def place(maker: str) -> str | None:
    """The country after the last comma, with or without the word for republic."""
    said = lower(maker.rsplit(",", 1)[-1]).strip(" .")
    return PLACES.get(said, PLACES.get(said.removesuffix(" respublikası"))) if "," in maker else None


def firms(r: dict) -> set[str]:
    return {lower(f).strip(" ,") for f in r[MAKER].split(";") if f.strip()}


def sole_maker(r: dict) -> str | None:
    """The country of the only firm listed. Two firms give nothing: either may only pack or release."""
    listed = firms(r)
    return place(listed.pop()) if len(listed) == 1 else None


def name_of(r: dict) -> str:
    """The active ingredient without its strength. Empty for a mixture, and where the cell does not open with a plain name."""
    said = lower(r[NAME])
    if len(re.findall(r"\d\s*(?:mg|mcg|µg|g|iu|ml|%)", re.sub(r"\([^()]*\)|/\s*[\d.,]*\s*ml", "", said).split(";")[0].split(" mg,")[0])) > 1 or re.search(r"\d\s*(?:mg|g|mcg|%)[^;]*,\s*[a-z]{4}", said):
        return ""
    name = re.split(r"\s*[-–:]\s|\s\d|\s*[(,;*]", said)[0].strip(" .-")
    return name if re.fullmatch(r"[a-z][a-z -]{2,}", name) and not LOOSE.search(name) else ""


def text_of(r: dict) -> str:
    """The whole ingredient cell, for reading the type. "Free base" is chemistry, not an enzyme ending in -ase."""
    return re.sub(r"\bbase\b", "", lower(r[NAME]))


def medicines(listed: Iterable[dict]) -> Iterator[dict]:
    for r in listed:
        if "homeopat" not in lower(r[KIND]) + lower(r[FORM]) and not SOLVENT.search(lower(r[NAME])):
            yield r


def table(body: bytes) -> list[dict[str, str]]:
    """Cells hold line breaks, so the file is read as one stream."""
    return [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in csv.DictReader(io.StringIO(body.decode("utf-8-sig"), newline=""))]


def tally(listed: Iterable[dict]) -> dict[str, dict]:
    """Medicines made in each country by modality, each counted once."""
    return summarise((iso3, item, "named", medicine(text_of(r), codes(r[CODE])), name_of(r))
                     for r in medicines(listed) if (iso3 := sole_maker(r)) for item in kinds(text_of(r), codes(r[CODE]), bool(INJECTED.search(lower(r[FORM])))))


def named(listed: Iterable[dict]) -> Iterator[tuple]:
    """The only firm listed for each medicine, by name."""
    for r in medicines(listed):
        if iso3 := sole_maker(r):
            printed = next(f for f in r[MAKER].split(";") if f.strip()).strip(" ,\n").rsplit(",", 1)[0]
            for item in kinds(text_of(r), codes(r[CODE]), bool(INJECTED.search(lower(r[FORM])))):
                yield iso3, clean(printed, PLACES), f"{item}/commercial_dp", "named", name_of(r)


def register() -> tuple[str, list[dict]]:
    """The whole list, dated by its newest registration."""
    listed = table(fetch(FILE, "text/csv"))
    return max(datetime.strptime(r[SINCE], "%d.%m.%Y").date().isoformat() for r in listed if re.fullmatch(r"\d\d\.\d\d\.\d{4}", r[SINCE])), listed


def approved(listed: Iterable[dict]) -> Iterator[tuple[str, str]]:
    """(ATC code, name) for each medicine."""
    for r in medicines(listed):
        for code in codes(r[CODE])[:1]:
            yield code, name_of(r)


def main() -> None:
    as_of, listed = register()
    strange = {f.rsplit(",", 1)[-1].strip() for r in listed for f in firms(r) if not place(f)}
    print("azerbaijan: places not recognised:", sorted(strange))
    save_refreshed("azerbaijan_makers.json", {"source_id": "azerbaijan_register", "data_as_of": as_of, "retrieved_at": now(), "countries": (counted := tally(listed)), "makers": gather(named(listed), counted)},
                   size=lambda cs: sum(x["medicines"] for c in cs.values() for x in c.values()))


if __name__ == "__main__":
    main()
