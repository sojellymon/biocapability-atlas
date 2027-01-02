"""Makers' names as national medicine registers print them, made ready to show.

Registers outside the English-speaking world print legal forms in their own language, before or after the name, and
repeat the country. This cuts a name down to the company. Joining spellings of one company is left to companies.py and
`data/curated/company_names.csv`.

A name that is a description in the register's own language ("State enterprise plant of ...") cannot be shown as a
company's name, so it is left out rather than translated.
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from collections.abc import Iterable

FORMS = (r"san(?:ayi+|\.)? ?(?:ve|və|&)? ?tic(?:aret|\.)?|sanayi+|anonim (?:ş|s)irk[eə]ti|a\.? ?[şș]\.?|ltd\.? ?[şș]ti\.?|limited şirkəti|"
         r"açıq səhmdar cəmiyyəti|qapalı səhmdar cəmiyyəti|ictimai səhmdar cəmiyyəti|məhdud məsuliyyətli cəmiyyəti|səhmdar cəmiyyəti|mmmc|bmmc|mmc|asc|qsc|ösc|i[sş]c|eim|eiş|eib|"
         r"î\.? ?c\.? ?s\.?|î\.? ?m\.?|im|îu|saî|sad|sap|s\.c\.?|sc|srl|up|rup|rum|um|too|ooo|oao|zao|pao|pjsc|ojsc|cjsc|jsc|uab|sia|"
         r"gesellschaft m\.? ?b\.? ?h\.?|ges\.? ?m\.? ?b\.? ?h\.?|gmbh(?: ?& ?(?:co|ko)\.?)?(?: ?,? ?kg(?:aa)?\.?)?|sp\.? ?z\.? ?o\.? ?o\.?|spol\. ?s ?r\. ?o\.?|s\.? ?r\.? ?o\.?|k\.s\.?|d\. ?d\.?|dd|a\.? ?d\.?|ad|ead|eood|ood|"
         r"s\.? ?a\.? ?e\.?|s\.? ?a\.? ?i\.? ?c\.?(?: ?f\.?)?|s\.a\.q\. ?e ?i\.?|sh\.? ?a\.?|a\.? ?v\.? ?e\.?|a\.? ?b\.? ?e\.? ?e\.?|o[uü]|oyj|oy|q\.?s\.?c\.?|plc|saoc|berhad|corpn\.?|ltda\.?|e\.?i\.?r\.?l\.?|"
         r"prat|at|tov|pat|fop|tdv|dp|kp|llp|public co")
TAIL = re.compile(rf"[\s,.(-]+(?:{FORMS})[\s.,)]*$", re.I)
HEAD = re.compile(r"^(?:mmmc|bmmc|(?:mm )?(?:mmc|asc|qsc)(?! healthcare)|mm(?= jur)|eim|eiş|îm|im|îu|î\.?c\.?s\.?|cc|sc|s\.c\.?|up|rup|um|too|ooo|sia|prat|at|tov|pat|sa|les|the)\b\.?\s+(?=\S)", re.I)
PLANT = re.compile(r"(?:\s*[-,/–]\s*|\s+)(?:plant|site|unit|factory|branch|division)\b.*$", re.I)
TURKISH = re.compile(r"(?<=[\w.]) +(?:ve +)?san(?:\.|ay?[iı]+|yi)?(?: .*)?$", re.I)  # "Sanayi ve Ticaret": industry and trade
CYRILLIC = str.maketrans("АСМЕОРТҫҪ", "ACMEOPTçÇ")  # typed by mistake in Latin names
DOTS = str.maketrans("ıİ", "iI")  # Azerbaijani letters in names that are not Turkish
LOCAL = re.compile(r"ə|müəssis|dövlət|zavod|nümay|istehsal|combinat|compania|uzina|filial|farmaceutică|întreprindere|підпри", re.I)  # a description, not a name


def clean(printed: str, countries: Iterable[str] = ()) -> str | None:
    """The company's name, or None where the entry is a description rather than a name."""
    name = " ".join(re.sub(r"[\"“”«»„]|(?<!\w)['‘’]|['‘’](?!\w)", " ", unicodedata.normalize("NFC", printed).replace("i̇", "i")).replace("’", "'").split())
    if LOCAL.search(name):
        return None
    name = re.split(r"\s+[\[(](?!p\)|india|pvt)", name, flags=re.I)[0].strip(" ,")
    if "," in name and re.sub(r" respublikası$", "", name.rsplit(",", 1)[1].strip(" .").lower().replace("i̇", "i")) in countries:
        name = name.rsplit(",", 1)[0]
    if re.search(r"[A-Za-z]", name):
        name = name.translate(CYRILLIC)
    if re.search(r"ila[cç]|kimya|sa[gğ]l[iı]k|holding", name.replace("İ", "i").replace("I", "i"), re.I):
        name = TURKISH.sub("", name)
    else:
        name = name.translate(DOTS)
    for _ in range(6):
        before = name
        name = HEAD.sub("", TAIL.sub("", PLANT.sub("", name)).strip(" ,.-&/"))
        if name == before:
            break
    return name if re.search(r"[^\W\d_]{2}", name) else None


def gather(found: Iterable[tuple[str, str, str, str, str]], counted: dict[str, dict]) -> dict[str, dict]:
    """Medicines by country, maker and entry, from (country, maker, modality/stage, "stated" or "named", medicine).

    Only entries the register already counts for the country are kept, so that one stray line names nobody. A register's
    stated step is kept apart from a bare listing, because it is the firmer record.
    """
    held: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(set))))
    for iso3, name, cell, how, medicine in found:
        if name and medicine and cell in counted.get(iso3, {}):
            held[iso3][name][cell][how].add(medicine)
    return {iso3: {name: {cell: {how: sorted(m) for how, m in hows.items()} for cell, hows in cells.items()} for name, cells in firms.items()} for iso3, firms in held.items()}
