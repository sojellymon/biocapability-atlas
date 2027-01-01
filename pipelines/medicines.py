"""Medicines by name: where official records say each is made, as active substance and as finished medicine.

The same records as the company lists, arranged by medicine. Sources print one medicine many ways
("adalimumab-aqvh", "Amoxicillin (trihydrate) Capsules, hard 500mg"), so a name is reduced to its
ingredients: salts, strengths, forms and the US suffix for biologics are dropped. Two names are joined only when
what is left is the same, or when `data/curated/medicine_names.csv` says they are one medicine.
Certificates and licence lists name no medicine, so they are left out.
"""
from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Iterator

from companies import LABEL, NOT_THE_MAKER
from ema_sites import DOCUMENT
from who_pq import BASE

EXAMPLES = 3
# Vaccines and blood products are printed as long descriptions. First match wins.
GROUPS = [(re.compile(rx, re.I), label) for rx, label in (
    (r"(?=.*covid)(?=.*influenza)", "COVID-19 and influenza vaccine"), (r"covid", "COVID-19 vaccine"),
    (r"h5n|pandemic.*influenza|influenza.*pandemic|zoonotic influenza", "Pandemic influenza vaccine"),
    (r"influenza (vaccine|a virus)|influenza, seasonal|influenza.*mrna", "Influenza vaccine"),
    (r"(?=.*diphtheria)(?=.*tetan)(?=.*pertussis)(?=.*(hepatitis b|haemophilus|polio))", "Diphtheria, tetanus and pertussis combination vaccine"),
    (r"(?=.*diphtheria)(?=.*tetan)(?=.*pertussis)", "Diphtheria, tetanus and pertussis vaccine"),
    (r"meningococcal group b", "Meningococcal B vaccine"), (r"menin?gococcal|neisseria meningitidis", "Meningococcal conjugate vaccine"),
    (r"(?=.*diphtheria)(?=.*tetan)", "Diphtheria and tetanus vaccine"), (r"haemophilus influenzae type b", "Haemophilus influenzae type b vaccine"),
    (r"(?=.*hepatitis.a)(?=.*hepatitis.b).*vaccine", "Hepatitis A and B vaccine"), (r"^hepatitis.a\b", "Hepatitis A vaccine"),
    (r"^hepatitis.b( \(paediatric\)|$|.*(vaccine|surface antigen))", "Hepatitis B vaccine"),
    (r"measles.*varicella", "Measles, mumps, rubella and varicella vaccine"), (r"measles.*mumps", "Measles, mumps and rubella vaccine"),
    (r"measles.*rubella", "Measles and rubella vaccine"), (r"^measles", "Measles vaccine"), (r"^rubella", "Rubella vaccine"), (r"^varicella", "Varicella vaccine"),
    (r"polio", "Polio vaccine"), (r"papillomavirus", "Human papillomavirus vaccine"), (r"pneumococcal", "Pneumococcal conjugate vaccine"),
    (r"^rabies (virus|vaccine)|^rabies$", "Rabies vaccine"), (r"yellow fever", "Yellow fever vaccine"), (r"typhoid|salmonella typhi", "Typhoid vaccine"),
    (r"cholera", "Cholera vaccine"), (r"rotavirus", "Rotavirus vaccine"), (r"respiratory syncytial virus.*vaccine", "Respiratory syncytial virus vaccine"),
    (r"japanese encephalitis", "Japanese encephalitis vaccine"), (r"tick-borne", "Tick-borne encephalitis vaccine"), (r"chikungunya", "Chikungunya vaccine"),
    (r"^dengue", "Dengue vaccine"), (r"^ebola.*(vaccine|vsv)", "Ebola vaccine"), (r"smallpox|mpox|monkeypox", "Smallpox and mpox vaccine"), (r"herpes zoster", "Shingles vaccine"),
    (r"^malaria$", "Malaria vaccine"), (r"^bcg$", "BCG vaccine"), (r"^tetanus toxoid$", "Tetanus vaccine"), (r"anthrax vaccine", "Anthrax vaccine"), (r"^pertussis vaccine", "Pertussis vaccine"),
    (r"hepatitis b immun", "Hepatitis B immunoglobulin"), (r"rabies immun", "Rabies immunoglobulin"), (r"tetanus immun", "Tetanus immunoglobulin"), (r"anthrax immun", "Anthrax immunoglobulin"),
    (r"cytomegalovirus immun", "Cytomegalovirus immunoglobulin"), (r"rho\(d\)", "Anti-D immunoglobulin"), (r"^immune globulin|human (normal )?immunoglobulin", "Human normal immunoglobulin"),
    (r"^(human )?albumin( \(?human\)?)?$", "Human albumin"), (r"alpha.?1.?-proteinase", "Alpha-1 proteinase inhibitor"), (r"c1.*inhibitor", "C1 inhibitor"),
    (r"(?=.*(antihemophilic|factor viii))(?=.*von willebrand)", "Factor VIII and von Willebrand factor"), (r"^antihemophilic factor[ ,(]*human", "Human factor VIII"),
    (r"^coagulation factor ix.*human", "Human factor IX"), (r"(?=.*fibrinogen)(?=.*thrombin)", "Human fibrinogen and thrombin"), (r"fibrinogen", "Human fibrinogen"),
    (r"coagulation factor x\b", "Human factor X"), (r"protein c\b", "Human protein C"), (r"(?=.*(iso)?leucine)(?=.*valine)", "Amino acids for infusion"), (r"^(sterile )?water\b", "Water for injections"),
    (r"anticoagulant|red cell preserv|\bas-[135]\b|cpda|platelet additive|^cp2d", "Anticoagulant and blood storage solutions"), (r"phosphate.*(mono|di)basic|(mono|di)basic.*phosphate", "Electrolyte solutions"),
    (r"(?=.*(polyethylene gly|peg.?3350))(?=.*(electrolyte|chloride))", "Macrogol and electrolytes"),
)]
# Simple salts are the medicine itself, so nothing is dropped from "magnesium sulfate" or "dimethyl fumarate".
WHOLE = set("sodium potassium calcium magnesium zinc iron ferrous ferric lithium barium copper cupric ammonium silver manganese aluminum aluminium lanthanum strontium thallous cesium "
            "dimethyl monomethyl diroximel glatiramer selenious amyl hydrogen benzyl methyl methylene sulfur".split())
SALT = re.compile(r"[ ,](hydrochloride|dihydrochloride|hcl|hydrobromide|dihydrobromide|sodium|disodium|trisodium|potassium|dipotassium|calcium|magnesium|maleate|dimaleate|mes[yi]late|dimesylate|bi?tartrate|hydrogen tartrate|tartrate|"
                  r"(hemi)?succinate|(hemi)?fumarate|disoproxil|alafenamide hemifumarate|sulfates?|sulphate|bisulfate|phosphate|diphosphate|acetate|citrate|bes[yi]late|tos[yi]late|ditosylate|(hemi|mono|di|tri|sesqui)?hydrate|anhydrous|nitrate|"
                  r"tromethamine|trometamol|meglumine|dimeglumine|hyclate|pamoate|embonate|gluconate|saccharate|aspartate|malate|arginine|erbumine|lactate|edisylate|napsylate|olamine|ethanolamine|sesquihydrate|heptahydrate|oxalate|ethanolate|esylate|lauryl|succinate er|cilexetil)$", re.I)
FORM = re.compile(r"(?<=\w\w)[ ,-]+(\(?[\d.]+ ?(mg|mcg|g|ml|%|units?|iu|meq)\b|[\d.]+ ?%|tablets?|capsules?|injection|injectable|solution|suspension|dispersion|cream|gel|ointment|lotion|lozenges?|foam|shampoo|spray|aerosol|powder|granules|"
                  r"concentrate|emulsion|syrup|patch|kit|pellets?|implant|insert|suppositor|elixir|drops|ophthalmic|opthalmic|topical|oral|vaginal|nasal|otic|rectal|intravenous|subcutaneous|sublingual|transdermal|inhalation|intensol|usp|"
                  r"extended|delayed|modified|sustained|immediate|film|chewable|for (oral|injection|infusion|inhalation|intra|sub|the)|in (sodium|dextrose|water|plastic|0\.)|system|generator|er$|xr$|dr$).*$", re.I)
SUFFIX = re.compile(r"(?<=[a-z]{3})-[a-z]{4}$")  # four letters without meaning that the FDA adds to each biologic
NUCLIDE = re.compile(r"\b(f|c|n|i|in|ga|cu|tc|ra|rb|xe|lu|y|sm|tl|zr)[ -]?(1[138]|13|6[478]|8[29]|99m|111|12[345]|131|133|153|177|201|223)\b", re.I)
JOIN = re.compile(r"\s*(?:,\s*and\s|,|;|/|\+|&|\band\b|\bwith\b)\s*")


class Names:
    """One printed name to one medicine. `table` holds other names for a medicine, such as the US and WHO ones.

    A row of kind "name" is shown and can be searched for. A row of kind "spelling" only joins a misprint or a form."""

    def __init__(self, table: list[dict[str, str]]):
        self.same = {r["name"].strip().lower(): r["medicine"].strip().lower() for r in table}
        self.also: dict[str, set[str]] = defaultdict(set)
        for r in table:
            if r["kind"] == "name":
                self.also[r["medicine"].strip().lower()].add(r["name"].strip())

    def part(self, name: str) -> str:
        """One ingredient, without its salt, strength or form."""
        name = SUFFIX.sub("", name.strip(" ,.-"))
        if name in self.same:
            return self.same[name]
        name = FORM.sub("", name).strip(" ,.-")
        while (m := SALT.search(name)) and name[:m.start()].strip(" ,") not in WHOLE:
            name = name[:m.start()].strip(" ,")
            if name in self.same:
                break
        return self.same.get(name, name)

    def medicine(self, printed: str) -> str | None:
        """The display name, or None if no ingredient is left to name."""
        text = " ".join(printed.replace("\u00a0", " ").split())
        for rx, label in GROUPS:
            if rx.search(text):
                return label
        text = SUFFIX.sub("", text.lower())
        text = re.sub(r"\((human|recombinant|equine|bovine)\)", r" \1", text)
        text = re.sub(r"^kit for the preparation of |^(ado|fam)-(?=trastuzumab)|\bas the \w+\b|[®™]", "", re.sub(r"\([^()]*\)|\[[^\]]*\]", " ", text))
        text = NUCLIDE.sub(lambda m: f"{m[1]}-{m[2]}", re.sub(r"(?<=\d),(?=\d)", "", text))
        text = " ".join(text.split()).strip(" ,-")
        if text in self.same:
            parts = [self.same[text]]
        else:
            # The form and strengths of a combination are printed after the last name: "abacavir/lamivudine tablet 600mg/300mg". A plus joins packs.
            parts = sorted({p for pack in text.split("+") for raw in JOIN.split(FORM.sub("", pack)) for p in self.part(raw).split(" and ") if p and re.search(r"[a-z]{3}", p) and not re.fullmatch(FORM_ALONE, p)})
        if not parts:
            return None
        if len(parts) > 2 and all(ELECTROLYTE.search(p) for p in parts):
            return "Electrolyte solutions"
        label = parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
        label = NUCLIDE.sub(lambda m: f"{m[1].capitalize()}-{m[2].lower()}", label)
        label = LETTER.sub(lambda m: m[0].upper(), label)
        return label[0].upper() + label[1:]


ELECTROLYTE = re.compile(r"^(sodium|potassium|calcium|magnesium|ammonium|zinc|glucose|lactic acid|lactate|acetic acid|citric acid|polyethylene glycol|macrogol|icodextrin|ascorbic acid)\b")
LETTER = re.compile(r"(?<=\b(?:cin|xin) )b\b|(?<=\btype )[ab]\b|\b(?:ii|iii|viii|ix)\b|(?<=factor )x\b")
FORM_ALONE = re.compile(r"(\d.*|water|(film-)?coated|hard|soft|dispersible|tablets?|capsules?|oral|for .*|mg|ml|cll|.*flavou?r( pack)?|sterile|null|placebo|sugar.coated|unspecified form|vial|usp|ndac|rectal|chewable|prolonged release|(ferrous|sugar).*|powder|solution|suspension)")


def ema_products(listed: dict) -> dict[str, tuple[str, str, bool]]:
    """Name, substance and whether it is a biosimilar, for each medicine the EMA has authorised, by its page name."""
    return {slug: (re.sub(r"\s*\(previously.*", "", name), substance, biosimilar) for slug, (name, substance, biosimilar) in listed.get("products", {}).items()}


def ema(snap: dict, listed: dict[str, tuple]) -> Iterator[tuple]:
    for slug, m in snap["medicines"].items():
        if slug in listed:
            for firm, iso3 in m.get("makers", ()):
                yield listed[slug][1], iso3, firm, m["items"], "commercial_ds", "official", snap["source_id"], (listed[slug][0], DOCUMENT.format(slug))


def who(snap: dict) -> Iterator[tuple]:
    for link, p in snap["products"].items():
        for step, firm, iso3 in p["sites"]:
            if not NOT_THE_MAKER.search(firm):
                yield p["product"], iso3, firm, [p["items"][step]], step, "proxy" if p["kind"] == "vaccine" else "official", snap["source_id"], (p["product"], BASE + link)


def us(snap: dict) -> Iterator[tuple]:
    for iso3, firms in snap["countries"].items():
        for firm, makes in firms.items():
            for cell, medicines in makes.items():
                item, step = cell.split("/")
                for name, label in medicines.items():
                    yield name, iso3, firm, [item], step, "proxy", snap["source_id"], (name.capitalize(), LABEL + label)


def by_medicine(records: Iterable[tuple], names: Names, shown: dict[str, str], countries: dict[str, str], listed: dict[str, tuple]) -> dict[str, dict]:
    """Every medicine with a named maker: what it is, its other names, and its makers country by country."""
    held: dict[str, dict] = defaultdict(lambda: defaultdict(lambda: defaultdict(dict)))
    items: dict[str, set[str]] = defaultdict(set)
    for printed, iso3, firm, kinds, step, cls, source, example in records:
        name, firm = names.medicine(printed), shown.get(firm)
        if not name or not firm:
            continue
        items[name].update(kinds)
        held[name][iso3][step, firm, cls, source].setdefault(example[1], example[0])
    brands: dict[str, set[str]] = defaultdict(set)
    for brand, substance, _ in listed.values():
        if (name := names.medicine(substance)) in held and name.split()[0].lower() not in brand.lower():
            brands[name].add(brand)
    out = {}
    for name, places in sorted(held.items(), key=lambda kv: kv[0].lower()):
        out[name] = {"items": sorted(items[name]), "also": sorted(names.also.get(name.lower(), ())), "brands": sorted(brands[name]), "made": [
            {"iso3": iso3, "makes": [{"axis": step, "company": firm, "evidence_class": cls, "source_id": source, "products": len(found), "examples": [[p, url] for url, p in sorted(found.items(), key=lambda x: (len(x[1]), x))[:EXAMPLES]]}
                                     for (step, firm, cls, source), found in sorted(places[iso3].items(), key=lambda kv: (kv[0][0] != "commercial_ds", kv[0][1].lower(), kv[0][3]))]}
            for iso3 in sorted(places, key=lambda k: countries[k])]}
    return out


def named(snaps: dict[str, dict], listed: dict[str, tuple]) -> Iterator[tuple]:
    """Every record that names both a medicine and its maker."""
    if snaps.get("ema_sites"):
        yield from ema(snaps["ema_sites"], listed)
    if snaps.get("who_makers"):
        yield from who(snaps["who_makers"])
    if snaps.get("us_labels"):
        yield from us(snaps["us_labels"])


def authorised(sites: dict, listed: dict[str, tuple], names: Names) -> list[dict]:
    """Each EU-authorised biologic whose document names where the active substance is made. The document names every maker authorised for it."""
    return [{"product": listed[slug][0], "medicine": names.medicine(listed[slug][1]), "biosimilar": listed[slug][2], "items": m["items"], "countries": m["countries"]}
            for slug, m in sites.get("medicines", {}).items() if slug in listed and m["countries"]]


def places(products: list[dict], modalities: list[str]) -> list[list]:
    """For the charts page: each product, its modality and the countries with a named maker, by modality and then name, never by count."""
    found = [[p["product"], min(p["items"], key=modalities.index), sorted(set(p["countries"]))] for p in products]
    return sorted(found, key=lambda x: (modalities.index(x[1]), x[0].lower()))


def single(products: list[dict]) -> int:
    return sum(len(set(p["countries"])) == 1 for p in products)


def add_eu(made: dict[str, dict], products: list[dict]) -> None:
    """On each medicine: its EU products, how many have makers in one country only, and how many are biosimilars."""
    grouped: dict[str, list] = defaultdict(list)
    for p in products:
        grouped[p["medicine"]].append(p)
    for name, mine in grouped.items():
        if name in made:
            made[name]["eu"] = {"products": len(mine), "single": single(mine), "biosimilars": sum(p["biosimilar"] for p in mine), "countries": len({k for p in mine for k in p["countries"]})}


def add_shortages(made: dict[str, dict], lists: list[dict], names: Names) -> None:
    """On each medicine: the shortages that regulators report for it now. Those of medicines with no page here are left out."""
    for snap in lists:
        for x in snap["shortages"]:
            entry = {k: v for k, v in x.items() if k != "substances"} | {"source_id": snap["source_id"]}
            for name in sorted({names.medicine(s) for s in x.get("substances", [x["name"]])} & made.keys()):
                made[name].setdefault("shortages", []).append(entry)
