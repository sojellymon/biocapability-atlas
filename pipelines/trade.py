"""BACI (CEPII): yearly pharma imports and exports by country and partner.

BACI comes out once a year, in January. The monthly job looks for a new release and downloads only when there is one.
Trade shows goods crossing a border, not where they were made, so nothing here ever feeds a tier.

By hand, from a file already downloaded: python pipelines/trade.py path/to/BACI_HS22_V202601.zip
"""
from __future__ import annotations

import csv
import io
import json
import re
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path

from common import REFRESHED, USER_AGENT, get_text, now, rows, save_refreshed, taxonomy

PAGE = "https://www.cepii.fr/CEPII/en/bdd_modele/bdd_modele_item.asp?id=37"
FILE = "https://www.cepii.fr/DATA_DOWNLOAD/baci/data/BACI_HS22_V{}.zip"
PARTNERS = 10  # named partners each way; the rest are summed
WEIGHED = 0.95  # tonnes are shown only when flows with a weight cover this share of the value


def newest(page: str) -> str:
    found = re.findall(r"BACI_HS22_V(\d{6})\.zip", page)
    if not found:
        raise SystemExit("trade: no HS 2022 file on the BACI page; its layout may have changed")
    return max(found)


def thousands(v: float) -> float:
    """Whole thousands of dollars. Smaller totals keep their decimals, so a tiny flow never reads as none."""
    return round(v) or round(v, 3)


class Total:
    """Value in thousands of dollars, and tonnes for the flows that give a weight."""

    def __init__(self) -> None:
        self.value = self.weighed = self.tonnes = 0.0

    def add(self, value: float, tonnes: float | None) -> None:
        self.value += value
        if tonnes is not None:
            self.weighed += value
            self.tonnes += tonnes

    def out(self) -> dict:
        enough = self.value and self.weighed >= WEIGHED * self.value
        return {"value": thousands(self.value), "tonnes": (round(self.tonnes) or round(self.tonnes, 3)) if enough else None}


def tally(flows: Iterable[list[str]], groups: dict[str, dict], codes: dict[str, str], known: set[str]) -> tuple[dict, list[str]]:
    """Totals per year, and the largest partners in the latest year, for each country, product group and direction."""
    prefixes = {g: tuple(v["codes"]) for g, v in groups.items()}
    member: dict[str, list[str]] = {}
    totals: dict = defaultdict(Total)
    for year, seller, buyer, code, value, tonnes in flows:
        if code not in member:
            member[code] = [g for g, p in prefixes.items() if code.startswith(p)]
        weight = float(tonnes) if tonnes not in ("", "NA") else None
        a, b = codes[seller], codes[buyer]
        for g in member[code]:
            for me, way, other in ((a, "exports", b), (b, "imports", a)):
                if me in known:
                    totals[me, g, way, year, ""].add(float(value), weight)
                    totals[me, g, way, year, other].add(float(value), weight)
    years = sorted({k[3] for k in totals})
    partners: dict = defaultdict(list)
    out: dict = {}
    for (me, g, way, year, other), t in totals.items():
        if not other:
            out.setdefault(me, {}).setdefault(g, {}).setdefault(way, {"years": {}})["years"][year] = t.out()
        elif year == years[-1]:
            partners[me, g, way].append((other, t))
    for (me, g, way), found in partners.items():
        found.sort(key=lambda x: (-x[1].value, x[0]))
        out[me][g][way] |= {"partners": [{"iso3": other} | t.out() for other, t in found[:PARTNERS]], "partner_count": len(found)}
    return out, years


def read(archive: zipfile.ZipFile, groups: dict[str, dict]) -> Iterable[list[str]]:
    """Rows for our product codes only. The files hold about 11 million rows a year, so most are dropped before parsing."""
    wanted = tuple({c.encode() for v in groups.values() for c in v["codes"]})
    for name in sorted(n for n in archive.namelist() if re.fullmatch(r"BACI_HS22_Y\d{4}_V\d{6}\.csv", n)):
        with archive.open(name) as f:
            if next(f).strip() != b"t,i,j,k,v,q":
                raise SystemExit(f"trade: {name} has new columns")
            for line in f:
                row = line.split(b",")
                if row[3].startswith(wanted):
                    yield [x.strip().decode() for x in row]


def table(archive: zipfile.ZipFile, prefix: str) -> list[dict[str, str]]:
    name = next(n for n in archive.namelist() if n.startswith(prefix))
    return list(csv.DictReader(io.TextIOWrapper(archive.open(name), encoding="utf-8")))


def load(path: Path, release: str) -> None:
    groups, known = taxonomy()["trade_groups"], {r["iso3"] for r in rows("countries.csv")}
    with zipfile.ZipFile(path) as archive:
        places = table(archive, "country_codes")
        released = re.search(r"Release Date: (\d{4}) (\d\d) (\d\d)", archive.read("Readme.txt").decode("utf-8"))
        if not released:
            raise SystemExit("trade: no release date in the BACI readme")
        listed = {r["code"] for r in table(archive, "product_codes")}
        if gone := [c for v in groups.values() for c in v["codes"] if not any(x.startswith(c) for x in listed)]:
            raise SystemExit(f"trade: codes missing from BACI: {', '.join(gone)}")
        countries, years = tally(read(archive, groups), groups, {r["country_code"]: r["country_iso3"] for r in places}, known)
    used = {p["iso3"] for c in countries.values() for g in c.values() for way in g.values() for p in way.get("partners", [])}
    save_refreshed("trade.json", {
        "source_id": "baci",
        "data_as_of": years[-1],
        "release": release,
        "released": "-".join(released.groups()),
        "retrieved_at": now(),
        "years": years,
        "other_places": {r["country_iso3"]: r["country_name"] for r in places if r["country_iso3"] in used - known},
        "countries": countries,
    }, size=lambda c: round(sum(g["exports"]["years"].get(years[-1], {"value": 0})["value"] for x in c.values() if "exports" in (g := x.get("all", {})))))


def main() -> None:
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        return load(path, newest(path.name))
    release = newest(get_text(PAGE))
    held = REFRESHED / "trade.json"
    if held.exists() and json.loads(held.read_text(encoding="utf-8"))["release"] >= release:
        return print(f"trade.json: {release} is still the newest release")
    with tempfile.NamedTemporaryFile(suffix=".zip") as f:
        req = urllib.request.Request(FILE.format(release), headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as r:
            shutil.copyfileobj(r, f)
        f.flush()
        load(Path(f.name), release)


if __name__ == "__main__":
    main()
