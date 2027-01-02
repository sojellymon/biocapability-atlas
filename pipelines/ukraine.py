"""Ukraine's State Register of Medicines: where the medicines sold there are made, and what is approved.

The register names up to five makers for each medicine, with the country and often the step each one does.
It covers imports too, so it says something about every country that supplies Ukraine. Only counts of
medicines are kept for other countries: their makers are printed in Ukrainian spelling, which cannot be turned back
into the name the firm uses. Makers in Ukraine are named, in the official Latin spelling. Addresses are never stored.

A maker counts in two cases: the register states a production step for it ("stated"), or it is the only
maker listed and no step is given ("named"). Firms listed only for packing, testing or releasing batches never count.
"""
from __future__ import annotations

import csv
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from datetime import date, datetime

from common import fetch, get_json, now, save_refreshed
from fda_labels import BROAD, NAMES, NEITHER
from register_names import clean, gather

PAGE = "https://data.gov.ua/dataset/reestr_likarskyh_zasobiv_moz"
API = "https://data.gov.ua/api/3/action/package_show?id=reestr_likarskyh_zasobiv_moz"
EXAMPLES = 3
COUNTRIES = {
    "ARE": "оае|об'єднані арабські емірати", "ARG": "аргентина|республіка аргентина|аргентинська республіка", "ARM": "вірменія|республіка вірменія", "AUS": "австралія", "AUT": "австрія",
    "AZE": "азербайджан", "BEL": "бельгія", "BGD": "бангладеш", "BGR": "болгарія|республіка болгарія", "BIH": "боснія і герцеговина|боснія та герцеговина", "BLR": "білорусь|республіка білорусь", "BRA": "бразилія|федеративна республіка бразилія",
    "CAN": "канада", "CHE": "швейцарія", "CHL": "чилі|чілі", "CHN": "китай|китайська народна республіка|народна республіка китай|кнр", "COL": "колумбія", "CUB": "куба|республіка куба", "CYP": "кіпр",
    "CZE": "чеська республіка|чехія", "DEU": "німеччина|федеративна республіка німеччини|федеративна республіка німеччина", "DNK": "данія", "EGY": "єгипет|арабська республіка єгипет", "ESP": "іспанія", "EST": "естонія",
    "FIN": "фінляндія", "FRA": "франція", "GBR": "велика британія|великобританія|сполучене королівство|об'єднане королівство|шотландія", "GEO": "грузія", "GRC": "греція", "HRV": "хорватія", "HUN": "угорщина",
    "IDN": "індонезія", "IND": "індія", "IRL": "ірландія", "IRN": "іран", "ISL": "ісландія", "ISR": "ізраїль", "ITA": "італія", "JOR": "йорданія", "JPN": "японія", "KAZ": "казахстан|республіка казахстан",
    "KOR": "корея|республіка корея|південна корея", "LTU": "литва", "LUX": "люксембург", "LVA": "латвія", "MAR": "марокко", "MCO": "монако", "MDA": "молдова|республіка молдова", "MEX": "мексика",
    "MKD": "північна македонія|республіка північна македонія", "MLT": "мальта", "MNE": "чорногорія", "MYS": "малайзія", "NLD": "нідерланди", "NOR": "норвегія", "NZL": "нова зеландія", "OMN": "оман",
    "PAK": "пакистан", "POL": "польща", "PRI": "пуерто-ріко|пуерто ріко|пуерто-ріко, сша|пуерто-ріко (сша)|пуерто ріко (сша)", "PRT": "португалія", "ROU": "румунія", "SAU": "саудівська аравія|королівство саудівська аравія",
    "SGP": "сінгапур", "SRB": "сербія|республіка сербія", "SVK": "словацька республіка|словаччина", "SVN": "словенія", "SWE": "швеція", "THA": "таїланд", "TUN": "туніс", "TUR": "туреччина", "TWN": "тайвань",
    "UKR": "україна", "URY": "уругвай", "USA": "сша|сполучені штати|сполучені штати америки|сполучені штати (сша)|сполучені штати америки (сша)", "UZB": "узбекистан|республіка узбекистан", "VNM": "в'єтнам", "ZAF": "південна африка|південно-африканська республіка|пар",
}
PLACES = {name: iso3 for iso3, names in COUNTRIES.items() for name in names.split("|")}

ANY_STEP = re.compile(r"контрол|випуск|пакуван|упаков|упакув|тестуван|випробуван|аналіз|стериліз|виробни[цк]|виробляє|виготовлен|стаді[їй]|цикл|in[ -]bulk|нерозфасован|маркуван|мікронізац|зберіган|дільниц|стерильн|ідентифікац|дослідженн|лал-тест|визначення|виробнич|формуван|наповнен|\bтест\b", re.I)
# Work on bulk goods made elsewhere, a step said to be left out, a diluent, or "the maker responsible for release", which is not production.
NOT_MAKING = re.compile(r"(?:з|із|зі)\s+(?:продукції|продукту|форми|нерозфасован\w*)[^,;]*|(?:крім|окрім|за винятком|не включаючи|виключаючи)[^,;]*|[^,;]*розчинник[^,;]*|контрол\w* виробництва|випуск\w* серії in[ -]bulk|виробництв\w* проміжн\w*[^,;]*|"
                        r"виробни\w*,?\s*(?:що|який)?\s*(?:є\s+)?(?:відповіда\w+)\s+за\s+(?!виробництв)[^,;]*", re.I)
MAKING = re.compile(r"виробництв|повн\w+ (?:виробнич\w+ )?(?:цикл|процес)|[ву]сі стадії|in[ -]bulk|нерозфасован\w* (?:продук|лікар|форм)|виготовлення|формування[^;]*наповнення", re.I)
INJECTED = re.compile(r"ін.?єкц|інфуз|ліофіліз", re.I)
SUBSTANCE = re.compile(r"субстанц", re.I)
PLASMA = ("J06BA", "J06BB", "B05AA01", "B02BD")


def day(text: str) -> str:
    return datetime.strptime(text, "%d.%m.%Y").date().isoformat()


def table(body: bytes) -> list[dict[str, str]]:
    rows = list(csv.DictReader(body.decode("cp1251", "replace").splitlines(True), delimiter=";"))
    return [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in rows]


def current(rows: Iterable[dict[str, str]], as_of: str) -> Iterator[dict[str, str]]:
    """Entries in force on the register's date. Homeopathic products are left out."""
    for r in rows:
        if r["Дострокове припинення"] == "Так" or r["Гомеопатичний ЛЗ"] == "Так":
            continue
        if re.fullmatch(r"\d\d\.\d\d\.\d{4}", r["Дата закінчення"]) and day(r["Дата закінчення"]) < as_of:
            continue
        yield r


def step(maker: str) -> bool | None:
    """True if a production step is stated, False if only other steps are, None if no step is given."""
    said = " ; ".join(re.findall(r"\(([^()]*(?:\([^()]*\)[^()]*)*)", maker))
    if not ANY_STEP.search(said):
        return None
    if re.search(r":\s*розчинник\s*$", said, re.I):  # the whole entry is about the diluent
        return False
    return bool(MAKING.search(NOT_MAKING.sub(" ", said)))


def makers(r: dict[str, str]) -> list[tuple[str, str]]:
    """(maker as printed, country) pairs. One box can hold several firms; they are paired only when names and countries match up."""
    out = []
    for n in range(1, 6):
        name, place = r[f"Виробник {n}: назва українською"], r[f"Виробник {n}: країна"].replace("’", "'").lower()
        if not place:
            continue
        if place in PLACES:
            out.append((name, PLACES[place]))
            continue
        places, names = [p.strip() for p in place.split("/")], [x for x in re.split(r"\s*/\s*(?![^(]*\))", name) if x]
        if len(set(places)) == 1 and places[0] in PLACES:
            out.append((name, PLACES[places[0]]))
        elif len(places) == len(names):
            out += [(x, PLACES[p]) for x, p in zip(names, places) if p in PLACES]
    return out


def name_of(r: dict[str, str]) -> str:
    """The international name. The register writes "Comb drug" for mixtures, which names nothing."""
    inn = " ".join(r["Міжнародне непатентоване найменування"].replace("*", " ").split()).lower()
    return "" if inn in ("comb drug", "mono") else inn


def items(r: dict[str, str]) -> set[tuple[str, str]]:
    """The modality and stage an entry shows for its maker. Nothing for herbal products, or biologicals whose type the name does not give."""
    inn, code = name_of(r), r["Код АТС 1"].upper()
    if not inn:
        return set()
    special = next((k for k, rx in NAMES.items() if re.search(rx, inn)), None)
    biological = r["ЛЗ біологічного походження"] == "Так" or r["Тип ЛЗ"] == "Імунобіологічний"
    plain = not special and not biological and r["ЛЗ рослинного походження"] != "Так" and not NEITHER.search(inn)
    if SUBSTANCE.search(r["Форма випуску"]):
        return {("sm_api", "commercial_ds")} if plain else set()
    out = set()
    if code.startswith("J07"):
        special = "mrna" if "meran" in inn else "vaccine"
    elif code.startswith(("V09", "V10")):
        special = "radio"
    elif code.startswith(PLASMA) and not special and not re.search(r"alfa|beta|gamma|recombinant", inn):
        special = "plasma"
    if special:
        out.add((special, "commercial_dp"))
    if INJECTED.search(r["Форма випуску"]):
        out.add(("fillfinish", "commercial_dp"))
    elif plain and not special:
        out.add(("sm_dp", "commercial_dp"))
    return out


def part(r: dict[str, str], maker: str, listed: list) -> str | None:
    """"stated" or "named" for a maker that counts, None for one that does not."""
    made = step(maker)
    # An active ingredient's own entry says what the firm makes, so no further step is needed.
    return "stated" if made or (made is None and len(listed) == 1 and SUBSTANCE.search(r["Форма випуску"])) else "named" if made is None and len(listed) == 1 and r["Кількість виробників"] == "1" else None


def tally(rows: Iterable[dict[str, str]]) -> dict[str, dict]:
    """Medicines made in each country by modality and stage, counted once by international name."""
    held: dict[str, dict[str, dict[str, set[str]]]] = defaultdict(lambda: defaultdict(lambda: {"stated": set(), "named": set()}))
    for r in rows:
        covers, listed = items(r), makers(r)
        inn = name_of(r)
        for name, iso3 in listed:
            if how := part(r, name, listed):
                for item, axis in covers:
                    held[iso3][f"{item}/{axis}"][how].add(inn)
    out: dict[str, dict] = {}
    for iso3, cells in held.items():
        for cell, found in cells.items():
            least = 2 if cell.split("/")[0] in BROAD else 1  # one stray entry must not make a country a producer
            how = "stated" if len(found["stated"]) >= least else "named"
            names = found["stated"] if how == "stated" else found["stated"] | found["named"]
            if len(names) >= least:
                out.setdefault(iso3, {})[cell] = {"medicines": len(names), "stated": how == "stated", "examples": sorted(names, key=lambda n: (len(n) < 5, len(n), n))[:EXAMPLES]}
    return out


# Ukraine's official romanisation (Cabinet of Ministers, 2010). Six letters are written differently at the start of a word.
LATIN = dict(zip("абвгґдежзиійклмнопрстуфхцчшщьюя", "a b v h g d e zh z y i i k l m n o p r s t u f kh ts ch sh shch  iu ia".split(" "))) | {"є": "ie", "ї": "i"}
FIRST = {"є": "ye", "ї": "yi", "й": "y", "ю": "yu", "я": "ya"}


def latin(name: str) -> str:
    text = re.sub(r"[\u02bc'’`´]", "", name.lower()).replace("зг", "zgh")
    return re.sub(r"(?<![a-z])[a-z]", lambda m: m[0].upper(), re.sub(r"(?<!\w)[єїйюя]", lambda m: FIRST[m[0]], text).translate(str.maketrans(LATIN)))


def brand(printed: str) -> str | None:
    """The name inside the innermost quotation marks, which is how Ukrainian firms are registered: ТОВ "Фармацевтична компанія "Здоров'я"."""
    quoted = [x.strip(" ,/") for x in re.split(r"[\"“”«»]", re.sub(r"(?<=\w)[’`](?=\w)", "'", printed.split("(")[0]))[1:]]
    return clean(latin(next((x for x in reversed(quoted) if len(x) > 2 and "україн" not in x.lower().split()[-1]), "")), ())


def named(rows: Iterable[dict[str, str]]) -> Iterator[tuple]:
    """Makers in Ukraine by name, on the same terms as tally()."""
    for r in rows:
        listed = makers(r)
        for printed, iso3 in listed:
            how = part(r, printed, listed)
            if iso3 == "UKR" and how:
                for item, axis in items(r):
                    yield iso3, brand(printed), f"{item}/{axis}", how, name_of(r)


def register() -> tuple[str, list[dict[str, str]]]:
    """The newest copy on Ukraine's open data portal, with its date."""
    files = [x for x in get_json(API)["result"]["resources"] if x["format"].upper() == "CSV" and x["url"].startswith("https://data.gov.ua/")]
    newest = max(files, key=lambda x: x["last_modified"] or x["created"])
    as_of = (newest["last_modified"] or newest["created"])[:10]
    return as_of, list(current(table(fetch(newest["url"], "text/csv")), as_of))


def approved(rows: Iterable[dict[str, str]]) -> Iterator[tuple[str, str]]:
    """(ATC code, international name) for each medicine; active ingredients on their own are not medicines."""
    for r in rows:
        if not SUBSTANCE.search(r["Форма випуску"]):
            for n in (1, 2, 3):
                if r[f"Код АТС {n}"]:
                    yield r[f"Код АТС {n}"], name_of(r)


def main() -> None:
    as_of, rows = register()
    date.fromisoformat(as_of)
    strange = {r[f"Виробник {n}: країна"] for r in rows for n in range(1, 6)} - {""}
    print("ukraine: places not recognised:", sorted(p for p in strange if not any(x.strip().replace("’", "'").lower() in PLACES for x in [p, *p.split("/")])))
    save_refreshed("ukraine_makers.json", {"source_id": "ukraine_register", "data_as_of": as_of, "retrieved_at": now(), "countries": (counted := tally(rows)), "makers": gather(named(rows), counted)},
                   size=lambda cs: sum(x["medicines"] for c in cs.values() for x in c.values()))


if __name__ == "__main__":
    main()
