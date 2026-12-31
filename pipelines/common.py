"""Shared helpers. Standard library only, so the monthly job has nothing to install."""
from __future__ import annotations

import csv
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


def rows(name: str) -> list[dict[str, str]]:
    with open(CURATED / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def taxonomy() -> dict:
    return json.loads((CURATED / "taxonomy.json").read_text(encoding="utf-8"))


def matcher(group: dict) -> dict[str, re.Pattern[str]]:
    return {k: re.compile(v["match"], re.I) for k, v in group.items() if v.get("match")}


def get_json(url: str, tries: int = 4) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise
        except (urllib.error.URLError, TimeoutError):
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
