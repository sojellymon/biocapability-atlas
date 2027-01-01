"""Colombia's list of current medicine codes: what is made in Colombia.

INVIMA licenses each product under a modality. "Fabricar y vender" (make and sell) and "fabricar y exportar" (make and
export) are for products made in Colombia; imported ones come under "importar". Decree 677 of 1995, article 14, sets
these out and contrasts "fabricar" with an imported product. The list names makers of imported products too, but not their
countries, so it says nothing about other places. Only counts and a few medicine names are kept, never makers.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlencode

from common import get_json, now, save_refreshed
from fda_labels import BROAD, NAMES
from national_approvals import COLOMBIA

EXAMPLES = 3
INJECTED = re.compile(r"inyec|infusi[oó]n", re.I)
PEPTIDES = {"H01BA01", "H01BB02"}  # vasopressin and oxytocin, which NAMES knows by their English names
NOT_CHEMICAL = ("J06", "J07", "L03", "B06AA", "V01", "V03AN", "V07", "V08", "V09", "V10", "A07FA", "A09AA", "B05AA")  # biologicals, allergens, gases, water, contrast media, enzymes


def items(code: str, name: str, form: str) -> set[str]:
    """The modalities a product shows, always as finished medicine. Vaccines, antisera and blood products are left out: the list gives their type too loosely."""
    special = "peptide" if code in PEPTIDES else next((k for k, rx in NAMES.items() if re.search(rx, name) or re.search(rx, re.sub("a$", "e", name))), None)
    out = {special} if special else set()
    if INJECTED.search(form):
        if not code.startswith("V07"):  # water for injection
            out.add("fillfinish")
    elif not special and not code.startswith(NOT_CHEMICAL):
        out.add("sm_dp")
    return out


def tally(products: list[dict]) -> dict[str, dict]:
    """Medicines by modality, each full ATC code counted once however many products carry it."""
    held: dict[str, dict[str, str]] = {}
    for p in products:
        code, name = p.get("atc", "").strip().upper(), " ".join(p.get("descripcionatc", "").split()).lower()
        if re.fullmatch(r"[A-Z]\d\d[A-Z]{2}\d\d", code) and name:
            for item in items(code, name, p.get("formafarmaceutica", "")):
                found = held.setdefault(item, {})
                found[code] = min(found.get(code, name), name, key=len)
    return {f"{item}/commercial_dp": {"medicines": len(found), "examples": sorted(set(found.values()), key=lambda n: (len(n) < 5, len(n), n))[:EXAMPLES]}
            for item, found in held.items() if len(found) >= (2 if item in BROAD else 1)}


def main() -> None:
    query = urlencode({"$select": "atc,descripcionatc,formafarmaceutica", "$group": "atc,descripcionatc,formafarmaceutica", "$order": "atc,descripcionatc,formafarmaceutica", "$limit": 50000,
                       "$where": "estadoregistro='Vigente' and estadocum='Activo' and muestramedica='No' and starts_with(modalidad,'FABRICAR')"})
    products = get_json(f"{COLOMBIA}resource/i7cb-raxc.json?{query}")
    changed = get_json(f"{COLOMBIA}api/views/i7cb-raxc.json")["rowsUpdatedAt"]
    save_refreshed("colombia_makers.json", {"source_id": "invima_cum", "data_as_of": datetime.fromtimestamp(changed, timezone.utc).date().isoformat(), "retrieved_at": now(),
                                            "countries": {"COL": cells} if (cells := tally(products)) else {}}, size=lambda cs: sum(x["medicines"] for x in cs["COL"].values()))


if __name__ == "__main__":
    main()
