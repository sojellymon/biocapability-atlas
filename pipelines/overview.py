"""The Overview map: five broad bands from strongest to weakest, worked out from four themes by fixed rules.

A band says how much capability the evidence held here shows. A country without enough evidence gets no band, never a low one.
The combined value stays in this file: the site shows bands and the steps behind them, not scores or positions.
Every setting is in `overview` in taxonomy.json; docs/scoring.md explains the choices.
"""
from __future__ import annotations


def step(value: float, floors: list[float]) -> int:
    """How many of the floors a value reaches, from 0 to 4."""
    return sum(value >= f for f in floors)


def modalities(cells: dict) -> float:
    """Modalities with manufacturing records of the country's own. One resting on signals alone counts half."""
    best: dict[str, float] = {}
    for key, x in cells.items():
        dimension, item, _ = key.split("/")
        if dimension == "modality" and x["evidence"] and not x.get("shared"):
            best[item] = max(best.get(item, 0), 1 if x["tier"] in ("T1", "T2") else 0.5)
    return sum(best.values())


def themes(c: dict, rules: dict, min_trials: int) -> dict[str, dict]:
    """The step from 0 to 4 on each theme that has enough evidence, with the figures behind it."""
    out, floors = {}, rules["steps"]
    trials = (c.get("trials") or {"total": 0})["total"]
    articles = sum((c.get("openalex", {}).get("modality") or {}).values())
    if trials >= min_trials:
        out["research"] = {"step": (step(trials, floors["trials"]) + step(articles, floors["articles"])) / 2, "trials": trials, "articles": articles}
    held, sites = modalities(c.get("cells", {})), c.get("decrs", {}).get("sites", 0)
    if held or sites:
        # The higher of the two: a maker that does not supply the US is not registered there, and records are still being gathered.
        count = len({k.split("/")[1] for k, x in c["cells"].items() if k.startswith("modality/") and x["evidence"] and not x.get("shared")}) if held else 0
        out["manufacturing"] = {"step": max(step(held, floors["modalities"]), step(sites, floors["sites"])), "modalities": count, "sites": sites}
    if c["regulatory"]:
        out["regulator"] = {"step": max(rules["regulator"][r["status"]] for r in c["regulatory"])}
    if c.get("uhc"):
        out["health"] = {"step": 1 + step(c["uhc"]["value"], floors["health"]), "value": c["uhc"]["value"], "year": c["uhc"]["year"]}
    return out


def band(iso3: str, c: dict, rules: dict, min_trials: int) -> dict:
    """The band, 0 (weakest) to 4 (strongest), or None with the reason."""
    found = themes(c, rules, min_trials)
    if iso3 in rules["unbanded"]:
        return {"band": None, "why": rules["unbanded"][iso3], "themes": found}
    lacking = [text for theme, text in (("research", f"at least {min_trials} open trials"), ("manufacturing", "a manufacturing record or US-registered site")) if theme not in found]
    if lacking:
        return {"band": None, "why": f"A band needs {' and '.join(lacking)}.", "themes": found}
    weights = rules["weights"]
    # A theme with no evidence is left out, not counted as zero.
    value = sum(weights[t] * x["step"] for t, x in found.items()) / sum(weights[t] for t in found)
    return {"band": step(round(value, 6), rules["cuts"]), "themes": found}
