"""Brazil's GMP certificates: which companies' plants Anvisa has certified, and in which country.

Anvisa certifies plants in Brazil and every plant abroad that supplies Brazil. Two open files matter:
active ingredients, updated daily, and finished medicines, which stopped gaining certificates in June 2025.
Only certificates still in date are kept, and only the company, country, kind of product and certificate
number. The files also hold addresses and tax numbers, which are never stored.

Biological active ingredients are left out: the certificate does not say which modality they are.
"""
from __future__ import annotations

import csv
import re
from collections.abc import Iterator
from datetime import date, datetime
from html import unescape

from common import fetch, now, save_refreshed

FOLDER = "https://dados.anvisa.gov.br/dados/CONSULTAS/EMPRESA_FISCALIZACAO_PRODUTO/"
FILES = {"commercial_ds": "TA_CONSULTA_CBPF.CSV", "commercial_dp": "TA_CONSULTA_CBPF_MEDICAMENTO_DETALHE.CSV"}
FINISHED_UNTIL = "2025-06-30"  # the month the finished-medicine file last gained a certificate; move it if the file starts again
CHEMICAL = re.compile(r"INSUMOS FARMACÊUTICOS - .*(?:síntese|semissíntese|fermentação|extração)", re.I)
# Plant codes, units and remarks printed after the name.
AFTER = re.compile(r"\s*(?:-\s*[A-Z][. ]*\d{3,6}|[-–][^-–]*\b(?:site|plant|unit)\b.*|\([^()]*\)|\[[^\]]*\])\s*$", re.I)
# Listed under China, but the address on the certificate is in Taiwan.
IN_TAIWAN = re.compile(r"^(?:chirogate international|delta synthetic|sci pharmtech|scinopharm taiwan|syn tech chem)", re.I)
COUNTRIES = {
    "África do Sul": "ZAF", "Alemanha": "DEU", "Argentina": "ARG", "Austrália": "AUS", "Áustria": "AUT", "Bahamas": "BHS", "Bangladesh": "BGD", "Bélgica": "BEL",
    "Brasil": "BRA", "Bulgária": "BGR", "Canadá": "CAN", "Chile": "CHL", "China": "CHN", "Chipre": "CYP", "Cingapura": "SGP", "Singapura": "SGP", "Colômbia": "COL",
    "Coréia do Sul": "KOR", "Coreia do Sul": "KOR", "Costa Rica": "CRI", "Croácia": "HRV", "Cuba": "CUB", "Curaçao": "CUW", "Dinamarca": "DNK", "Egito": "EGY", "El Salvador": "SLV",
    "Emirados Árabes Unidos": "ARE", "Equador": "ECU", "Eslováquia": "SVK", "Eslovênia": "SVN", "Espanha": "ESP", "Estados Unidos da América": "USA", "Estônia": "EST",
    "Filipinas": "PHL", "Finlândia": "FIN", "França": "FRA", "Grécia": "GRC", "Holanda": "NLD", "Países Baixos": "NLD", "Hungria": "HUN", "Índia": "IND", "Indonésia": "IDN",
    "Inglaterra": "GBR", "Irã": "IRN", "Irlanda": "IRL", "Islândia": "ISL", "Israel": "ISR", "Itália": "ITA", "Japão": "JPN", "Jordânia": "JOR", "Letônia": "LVA", "Lituânia": "LTU",
    "Macedônia": "MKD", "Malásia": "MYS", "Malta": "MLT", "Marrocos": "MAR", "México": "MEX", "Mônaco": "MCO", "Noruega": "NOR", "Omã": "OMN", "Palestina": "PSE", "Panamá": "PAN",
    "Paraguai": "PRY", "Peru": "PER", "Polônia": "POL", "Porto Rico": "PRI", "Portugal": "PRT", "Reino Unido": "GBR", "Romênia": "ROU", "Rússia": "RUS", "San Marino": "SMR",
    "Sérvia": "SRB", "Suécia": "SWE", "Suíça": "CHE", "Tailândia": "THA", "Taiwan": "TWN", "Tcheca": "CZE", "Turquia": "TUR", "Ucrânia": "UKR", "Uruguai": "URY", "Venezuela": "VEN",
}
PLACES = {name.lower(): iso3 for name, iso3 in COUNTRIES.items()}


def table(body: bytes) -> Iterator[dict[str, str]]:
    return csv.DictReader(body.decode("cp1252", "replace").splitlines(), delimiter=";")


def item(step: str, row: dict[str, str]) -> str | None:
    """What the certificate covers, or None if it is not clear enough or not a medicine we class."""
    if step == "commercial_ds":
        return "sm_api" if CHEMICAL.search(row["ASSUNTO"]) else None
    if "Granel" not in row["ETAPASFABRICACAO"]:  # packing only
        return None
    line = row["LINHACBPF"].lower()
    if row["TIPOPETICAO"] == "Radiofármacos":
        return "radio"
    if line == "produtos estéreis":
        return "fillfinish"
    return "sm_dp" if line.endswith("não estéreis") and row["TIPOPETICAO"] != "Medicamentos biológicos" else None


def certificates(step: str, rows: Iterator[dict[str, str]], today: date) -> Iterator[list[str]]:
    """[company, country, item, step, certificate number, last valid day] for each certificate in date."""
    for r in rows:
        if r["NO_TIPO_CERTIFICADO"] != "CBPF" or r["STATUS"] != "VALIDO" or not r["DT_VALIDADE"]:
            continue
        until = datetime.strptime(r["DT_VALIDADE"][:10], "%m/%d/%Y").date()
        covers = item(step, r)
        if until < today or not covers:
            continue
        name = unescape(r["RAZAOSOCIAL_INSPECIONADA" if step == "commercial_ds" else "RAZAOSOCIAL"]).strip()
        while (cut := AFTER.sub("", name)) != name and cut:
            name = cut
        place = r["NO_PAIS_INSPECIONADA" if step == "commercial_ds" else "PAIS"]
        iso3 = "TWN" if IN_TAIWAN.search(name) else PLACES.get(re.split(r"[,(]", place)[0].strip().lower())
        if iso3 and name:
            yield [name, iso3, covers, step, r["NU_PROCESSO"], until.isoformat()]
        else:
            print("Unplaced:", name, "|", place)


def main() -> None:
    today = date.fromisoformat(now()[:10])
    found: list[list[str]] = []
    for step, file in FILES.items():
        got = {tuple(c) for c in certificates(step, table(fetch(FOLDER + file, "*/*")), today)}
        if not got:
            raise SystemExit(f"anvisa_gmp: no certificate in date in {file}; has it changed?")
        print(f"anvisa_gmp: {len(got)} in date in {file}")
        found += sorted(map(list, got))
    countries: dict[str, set[str]] = {}
    for name, iso3, *_ in found:
        countries.setdefault(iso3, set()).add(name)
    save_refreshed("anvisa_gmp.json", {
        "source_id": "anvisa_gmp", "data_as_of": today.isoformat(), "retrieved_at": now(), "certificates": found,
        "countries": {i: len(names) for i, names in countries.items()},
    }, size=lambda cs: sum(cs.values()))


if __name__ == "__main__":
    main()
