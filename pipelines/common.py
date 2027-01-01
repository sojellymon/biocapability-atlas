"""Shared helpers. Standard library only, so the monthly job has nothing to install."""
from __future__ import annotations

import csv
import gzip
import http.client
import json
import re
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CURATED = ROOT / "data" / "curated"
REFRESHED = ROOT / "data" / "refreshed"
USER_AGENT = "BioCapability-Atlas/0.1 (non-commercial; monthly refresh)"


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Row(dict):
    """A curated row that remembers its file and line, for error messages."""
    where = ""


def rows(name: str) -> list[dict[str, str]]:
    """Read a curated table: `name`, then any batch files in the folder of the same name.

    New rows go in a batch file of their own, so two pull requests never edit the same file.
    """
    main = CURATED / name
    table: list[dict[str, str]] = []
    header = None
    for path in (main, *sorted(main.with_suffix("").glob("*.csv"))):
        file = path.relative_to(CURATED).as_posix()
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            header = header or reader.fieldnames
            if reader.fieldnames != header:
                raise SystemExit(f"{file}: columns must match {name}")
            for r in reader:
                row = Row(r)
                row.where = f"{file} line {reader.line_num}"
                if None in r or None in r.values():
                    raise SystemExit(f"{row.where}: wrong number of columns")
                table.append(row)
    return table


def taxonomy() -> dict:
    return json.loads((CURATED / "taxonomy.json").read_text(encoding="utf-8"))


# Registry spellings that differ from ours. A refresh prints any it cannot place.
ALIASES = {
    "korea, republic of": "KOR", "republic of korea": "KOR",
    "korea, democratic people's republic of": "PRK",
    "russian federation": "RUS", "iran, islamic republic of": "IRN", "syrian arab republic": "SYR",
    "turkey": "TUR", "türkiye": "TUR",
    "people's republic of china": "CHN", "united kingdom of great britain and northern ireland": "GBR",
    "netherlands (kingdom of the)": "NLD", "kingdom of the netherlands": "NLD", "the netherlands": "NLD",
    "taiwan, china": "TWN", "china, province of taiwan": "TWN", "czechia": "CZE", "united states of america": "USA", "turkey (türkiye)": "TUR", "viet nam": "VNM", "czech republic": "CZE",
    "moldova, republic of": "MDA", "macedonia, the former yugoslav republic of": "MKD",
    "former yugoslav republic of macedonia": "MKD", "swaziland": "SWZ",
    "côte d'ivoire": "CIV", "cote d'ivoire": "CIV", "ivory coast": "CIV",
    "côte d’ivoire": "CIV", "the bahamas": "BHS",
    "bosnia & herzegovina": "BIH", "dominican rep.": "DOM", "trinidad & tobago": "TTO", "st. kitts & nevis": "KNA",
    "sint maarten": "SXM", "cabo verde": "CPV", "turks & caicos islands": "TCA", "st. vincent & grenadines": "VCT",
    "caribbean netherlands": "BES",
    "congo, the democratic republic of the": "COD", "congo": "COG", "the democratic republic of the congo": "COD",
    "democratic republic of the congo": "COD", "lao people's democratic republic": "LAO",
    "libyan arab jamahiriya": "LBY", "palestinian territories, occupied": "PSE", "palestinian territory, occupied": "PSE",
    "palestinian territories": "PSE", "the gambia": "GMB", "macau": "MAC", "burma": "MMR",
    "tanzania, united republic of": "TZA", "bolivia, plurinational state of": "BOL",
    "venezuela, bolivarian republic of": "VEN", "brunei darussalam": "BRN", "réunion": "REU", "reunion": "REU",
}


def country_lookup() -> dict[str, str]:
    return {r["name"].lower(): r["iso3"] for r in rows("countries.csv")} | ALIASES


def matcher(group: dict) -> dict[str, re.Pattern[str]]:
    return {k: re.compile(v["match"], re.I) for k, v in group.items() if v.get("match")}


def get_json(url: str) -> dict:
    return json.loads(fetch(url, "application/json"))


def get_text(url: str) -> str:
    return fetch(url, "text/html").decode("utf-8", "replace")


def fetch(url: str, accept: str, tries: int = 4, agent: str = USER_AGENT) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": agent, "Accept": accept, "Accept-Encoding": "gzip"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                return gzip.decompress(body) if r.headers.get("Content-Encoding") == "gzip" else body
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.IncompleteRead):
            if attempt == tries - 1:
                raise
        time.sleep(5 * 2**attempt)
    raise RuntimeError("unreachable")


def save_refreshed(name: str, new: dict, floor: float = 0.8, size: Callable[[dict], int] = len) -> None:
    """Write a snapshot, refusing one that lost over 20% of its countries, or of `size` if given.

    Refreshes publish without a person looking, and a shrunken result almost always
    means the source changed shape.
    """
    path = REFRESHED / name
    if not new["countries"]:
        raise SystemExit(f"{name}: no countries returned; keeping the previous snapshot")
    if path.exists():
        previous = json.loads(path.read_text(encoding="utf-8"))["countries"]
        for what, measure in (("countries", len), ("size", size)):
            old, got = measure(previous), measure(new["countries"])
            if got < floor * old:
                raise SystemExit(f"{name}: {what} fell from {old} to {got}; keeping the previous snapshot")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(new, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{name}: {len(new['countries'])} countries")
