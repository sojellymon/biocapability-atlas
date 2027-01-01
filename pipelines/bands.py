"""Keep a log of Overview bands that move, with the cause read off the figures behind them.

Compares today's bands with the last ones saved in data/refreshed/bands.json. The monthly refresh runs it before the build,
so the site can say whether a move came from new evidence, newer figures or a change of rule.
"""
from __future__ import annotations

import hashlib
import json
from datetime import date

from common import REFRESHED, taxonomy

PATH = REFRESHED / "bands.json"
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


def main() -> None:
    import build  # here, because build reads the file this writes
    today, tax = date.today(), taxonomy()
    now = {iso3: state(c) for iso3, c in build.build(today)["countries"].items()}
    saved = json.loads(PATH.read_text(encoding="utf-8")) if PATH.exists() else {"rules": rules_mark(tax), "countries": {}, "moves": []}
    moves = compare(saved, now, rules_mark(tax), today)
    PATH.write_text(json.dumps({"rules": rules_mark(tax), "saved": today.isoformat(), "countries": now, "moves": recent(moves + saved["moves"], today)},
                               indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"bands.json: {len(moves)} moved")


if __name__ == "__main__":
    main()
