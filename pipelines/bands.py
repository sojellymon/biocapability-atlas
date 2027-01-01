"""Keep a log of Overview bands that move, with the cause read off the figures behind them.

A pull request writes what it changed to a file of its own in data/refreshed/band_moves/, so two never edit the same lines:
    python pipelines/bands.py 2027-01-saudi-reports
The monthly refresh alone writes data/refreshed/bands.json. It folds those files in (--fold) before it reads any source and again
after, so the site can say whether a move came from new evidence, newer figures or a change of rule.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

from common import REFRESHED, taxonomy

PATH, FOLDER = REFRESHED / "bands.json", REFRESHED / "band_moves"
KEEP = 24  # months of moves kept
WORDS = {"trials": "open trials", "articles": "articles on the modalities tracked", "modalities": "modalities with a manufacturing record",
         "sites": "US-registered sites", "value": "WHO health service index"}


def state(c: dict) -> dict:
    """What a band rested on: each theme's step and the figures behind it."""
    o = c["overview"]
    return {"band": o["band"], "themes": {t: {k: v for k, v in x.items() if k == "step" or k in WORDS} for t, x in o["themes"].items()}}


def rules_mark(tax: dict) -> str:
    """Changes when the band rules in taxonomy.json do. The wording of labels does not count."""
    rules = {k: v for k, v in tax["overview"].items() if k not in ("bands", "labels", "near")}
    return hashlib.sha256(json.dumps([rules, tax["coverage_min_trials"]], sort_keys=True).encode()).hexdigest()[:12]


def cause(old: dict, new: dict, same_rules: bool) -> dict:
    """The kind of change, and the figures that moved on the themes whose step changed."""
    figures, stronger = [], "stronger manufacturing records"
    for theme in new["themes"] | old["themes"]:
        a, b = old["themes"].get(theme, {}), new["themes"].get(theme, {})
        if a.get("step") == b.get("step"):
            continue
        if theme == "regulator":
            figures.append("the regulator's place on WHO's lists changed")
        if a and b:
            moved = [f"{WORDS[k]}: {a.get(k, 0):,} to {b.get(k, 0):,}" for k in WORDS if a.get(k, 0) != b.get(k, 0)]
        else:  # a theme that did not count before has no earlier figure: it is unknown here, not zero
            moved = [f"{WORDS[k]}: {x[k]:,}, {'now' if b else 'no longer'} enough to count" for x in (a or b,) for k in WORDS if x.get(k)][:1]
        # The same number of modalities can rest on better records, which the count does not show.
        figures += moved or ([stronger if b["step"] > a["step"] else "weaker or older manufacturing records"] if theme == "manufacturing" and a and b else [])
    if not same_rules:
        kind = "rules"
    elif figures and all("manufacturing record" in f for f in figures):
        kind = "evidence"
    else:
        kind = "figures"
    return {"kind": kind, "figures": figures}


def compare(saved: dict, now: dict[str, dict], mark: str, today: date) -> list[dict]:
    """The moves since the last save, by country code."""
    return [{"date": today.isoformat(), "iso3": iso3, "from": old["band"], "to": new["band"]} | cause(old, new, saved["rules"] == mark)
            for iso3, new in sorted(now.items()) if (old := saved["countries"].get(iso3)) and old["band"] != new["band"]]


def recent(moves: list[dict], today: date) -> list[dict]:
    first = f"{today.year - KEEP // 12}{today.isoformat()[4:]}"
    return [m for m in moves if m["date"] >= first]


def difference(old: dict, new: dict) -> dict:
    """What changed in one country, with the value it changed from: {"band": [1, 2], "themes": {"manufacturing": [{...}, {...}]}}."""
    a, b = old["themes"], new["themes"]
    return {"band": [old["band"], new["band"]], "themes": {t: [a.get(t), b.get(t)] for t in sorted(a | b) if a.get(t) != b.get(t)}}


def fits(at: dict | None, d: dict) -> bool:
    return at is not None and at["band"] == d["band"][0] and all(at["themes"].get(t) == old for t, (old, _) in d["themes"].items())


def replay(saved: dict, files: list[dict]) -> dict:
    """The saved state with each pull request's changes on top.

    A change applies only where the country still stands as that pull request found it, whatever order the files are in. Where two
    changed the same country side by side, the second is left out, and the next run logs what is still missing from the real figures.
    """
    countries, moves, rules = dict(saved["countries"]), list(saved["moves"]), saved["rules"]
    for f in files:
        rules = f.get("rules", rules)
    waiting = [(f, iso3) for f in files for iso3 in f["countries"]]
    while ready := next((x for x in waiting if fits(countries.get(x[1]), x[0]["countries"][x[1]])), None):
        waiting.remove(ready)
        f, iso3 = ready
        d = f["countries"][iso3]
        themes = countries[iso3]["themes"] | {t: new for t, (_, new) in d["themes"].items()}
        countries[iso3] = {"band": d["band"][1], "themes": {t: x for t, x in themes.items() if x is not None}}
        moves = [m for m in f["moves"] if m["iso3"] == iso3] + moves
    return {"rules": rules, "countries": countries, "moves": sorted(moves, key=lambda m: m["date"], reverse=True)}


def load(path: Path = PATH, folder: Path = FOLDER, but: str = "") -> dict:
    """The last state and the moves, newest first. `but` leaves out one pull request's own file."""
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"rules": "", "countries": {}, "moves": []}
    return replay(saved, [json.loads(f.read_text(encoding="utf-8")) for f in sorted(folder.glob("*.json")) if f.stem != but])


def record(saved: dict, now: dict[str, dict], mark: str, today: date) -> dict:
    """One pull request's file: its moves, and every country whose figures it changed. Empty when it changed nothing."""
    changed = {iso3: difference(old, new) for iso3, new in sorted(now.items()) if (old := saved["countries"].get(iso3)) and old != new}
    if not changed and mark == saved["rules"]:
        return {}
    return {"moves": compare(saved, now, mark, today), "countries": changed} | ({"rules": mark} if mark != saved["rules"] else {})


def write(path: Path, data: dict) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    import build  # here, because build reads the files this writes
    if len(sys.argv) != 2 or not (sys.argv[1] == "--fold" or re.fullmatch(r"[a-z0-9][a-z0-9-]*", sys.argv[1])):
        raise SystemExit("In a pull request: python pipelines/bands.py NAME, such as 2027-01-saudi-reports. Only the monthly refresh uses --fold.")
    name, today, tax = sys.argv[1], date.today(), taxonomy()
    fold = name == "--fold"
    now = {iso3: state(c) for iso3, c in build.build(today)["countries"].items()}
    mark, saved = rules_mark(tax), load(but="" if fold else name)
    if fold:
        moves = compare(saved, now, mark, today)
        write(PATH, {"rules": mark, "saved": today.isoformat(), "countries": now, "moves": recent(moves + saved["moves"], today)})
        for f in FOLDER.glob("*.json"):
            f.unlink()
        print(f"bands.json: {len(moves)} moved")
        return
    mine, path = record(saved, now, mark, today), FOLDER / f"{name}.json"
    if mine:
        write(path, mine)
        print(f"{path.name}: {len(mine['moves'])} moved, {len(mine['countries'])} changed")
    else:
        path.unlink(missing_ok=True)
        print("Nothing changed, so there is no file to add")


if __name__ == "__main__":
    main()
