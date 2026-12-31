"""Therapeutic areas from the drug classes Anvisa, Brazil's regulator, gives its medicines.

Anvisa publishes no ATC code in its open data, only a class in Portuguese, spelled in several ways. The rules
read words in the class name. Classes that do not point to one area are left unplaced. Cancer medicines are
among them, because Anvisa's class does not separate blood cancers from solid tumours.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable

EXAMPLES = 3
SKIP = {"BAIXO RISCO", "DINAMIZADO"}  # low-risk products that need no registration, and homeopathic ones
CANCER = re.compile(r"ANTINEOPLASIC|CITOSTATIC")
RULES = {k: re.compile(v) for k, v in {
    "infect": r"VACINA|ANTIBIOTIC|ANTIBACTERIAN|ANTIVIR|RETROVIRA|ANTIN?-?I?NFECCIOS|CEFALOSPORIN|PENICILIN|TETRACICLIN|AMINOGLICOSID|MACROLID|QUINOLON|RIFAMPICIN|TUBERCUL|HANSENOSTAT"
              r"|ANTIMICOTIC|ANTI-?FUNGIC|MALARIC|HELMINTIC|AMEBICID|ANTIPARASIT|SULFAS|NITROFURAN|CLORANFENICOL",
    "cardio": r"HIPERTENSIVOS|BETABLOQUEADOR|DIURETIC|ANTICOAGULANTE|ANTITROMBOTIC|ANTIAGREGANTE|\bFIBRINOLITICOS|ANTIANGINOS|ANTIARRITMIC|CARDIAC|CARDIOVASCULAR|MIOCARDIO|NITRITOS|ANGIOTENSINA",
    "metabolic": r"DIABETIC|GLICEMIANTE|INSULINA|LIPEMIC|LIPIDEOS|TIREOIDE(?!OS)|TIREOIDEAN|ANTIGOTOS|OBESIDADE|ANOREXIC|ORLISTATE",
    "neuro": r"CONVULSIVANTE|EPILE|PARKINSON|ENXAQUECA|DEMENCIA|MIASTENIC",
    "mental": r"DEPRESSIVOS|PSICOTIC|NEUROLEPTIC|ANSIOLITIC|NICOTINA|TABAGIC|ANTIALCOOLIC",
    "resp": r"BRONCODILATADOR|ANTIASMATIC|OBSTRUTIVA DAS VIAS",
    "immuno": r"HISTAMINIC|ALERGIC|ALERGENO",
    "rare": r"ENZIMA PARA REPOSI|FATOR VIII|NITISINONA|QUELANTE DE FERRO",
    "ophth": r"OFTALMI|OFTALMOL|GLAUCOMA|APARELHO VISUAL|MIDRIATIC|MIOTICOS",
    "renal": r"DIALISE|HIPERFOSFATEMIA",
    "maternal": r"OCITOCIC",
    "gastro": r"ULCEROS|ANTIACID|\bLAXANTE|DIARR|ULCERA PEPTICA|PROTONS|HEPATOPROTETOR|COLERETIC|HEMORROID|TERAPIA BILIAR|ANTIFISETIC",
}.items()}
# Words that match a rule but mean something else: whatever a class says it excludes, and the parathyroid.
MISLEADING = re.compile(r"\bEXC(\.|L\b|LUSIVE\b|LUINDO\b).*|PARATIREOID\w*|PARATIREOIDEAN\w*")


def plain(text: str) -> str:
    """Capitals without accents."""
    return "".join(c for c in unicodedata.normalize("NFD", " ".join(text.split()).upper()) if not unicodedata.combining(c))


def areas(drug_class: str) -> set[str]:
    text = MISLEADING.sub(" ", plain(drug_class))
    return set() if CANCER.search(text) else {area for area, rx in RULES.items() if rx.search(text)}


def tally(rows: Iterable[dict]) -> dict:
    """Count each active ingredient, or fixed combination, once. Only registrations still active count.

    Anvisa writes the name in full, so two salts of one ingredient, or two spellings, count as two.
    """
    products: Counter[str] = Counter()
    found: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        name = ", ".join(sorted({x.strip() for x in re.split(r"[+,;]", " ".join(r["PRINCIPIO_ATIVO"].lower().split())) if x.strip()}))
        if r["SITUACAO_REGISTRO"] != "Ativo" or plain(r["CATEGORIA_REGULATORIA"]) in SKIP or not name:
            continue
        products[name] += 1
        found[name] |= areas(r["CLASSE_TERAPEUTICA"])
    area: dict[str, list[str]] = defaultdict(list)
    for name in sorted(products, key=lambda n: (-products[n], n)):
        for a in found[name]:
            area[a].append(name)
    return {"total": len(products), "placed": sum(bool(found[n]) for n in products), "area": {a: len(names) for a, names in area.items()},
            "examples": {a: [n for n in names if "," not in n][:EXAMPLES] for a, names in area.items()}}
