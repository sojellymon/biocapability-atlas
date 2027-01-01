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


def credit(plain: float, by_rate: float) -> dict:
    """The step after allowing for population: the mean of the step on the count and the step per million, if that is higher.

    It can only raise a step, so no country is marked down for being large.
    """
    raised = (plain + by_rate) / 2
    return {"step": raised, "raised": True} if raised > plain else {"step": plain}


def seen_open(c: dict) -> int:
    """Open trials on ClinicalTrials.gov, and the ones only the EU register lists here.

    Only says whether enough research has been seen. Steps rest on ClinicalTrials.gov alone, because other regions have no such second register.
    """
    return (c.get("trials") or {"total": 0})["total"] + (c.get("ctis") or {"extra": 0})["extra"]


def researched(c: dict, min_open: int, min_started: int) -> bool:
    """Enough trials to describe research: open now, or started over the last ten full years. Few open trials after many starts is a finding, not a gap."""
    return seen_open(c) >= min_open or sum((c.get("trends") or {}).get("started", [])) >= min_started


def themes(c: dict, rules: dict, min_trials: int) -> dict[str, dict]:
    """The step from 0 to 4 on each theme that has enough evidence, with the figures behind it."""
    out, floors, rates = {}, rules["steps"], rules["per_million"]
    people = (c.get("population") or {}).get("value")

    def per_million(n: int, kind: str) -> int:
        return step(n / people * 1e6, rates[kind]) if people else 0  # no population figure, no credit

    trials = (c.get("trials") or {"total": 0})["total"]
    articles = sum((c.get("openalex", {}).get("modality") or {}).values())
    if researched(c, min_trials, rules["started_trials"]):
        out["research"] = credit((step(trials, floors["trials"]) + step(articles, floors["articles"])) / 2,
                                 (per_million(trials, "trials") + per_million(articles, "articles")) / 2) | {"trials": trials, "articles": articles}
        if trials < min_trials <= seen_open(c):
            out["research"]["eu_only"] = c["ctis"]["extra"]
        elif trials < min_trials:
            out["research"]["started"] = sum(c["trends"]["started"])
    held, sites = modalities(c.get("cells", {})), c.get("decrs", {}).get("sites", 0)
    if held or sites:
        # The higher of the two: a maker that does not supply the US is not registered there, and records are still being gathered.
        count = len({k.split("/")[1] for k, x in c["cells"].items() if k.startswith("modality/") and x["evidence"] and not x.get("shared")}) if held else 0
        on_sites, on_records = credit(step(sites, floors["sites"]), per_million(sites, "sites")), {"step": step(held, floors["modalities"])}
        out["manufacturing"] = max(on_records, on_sites, key=lambda x: x["step"]) | {"modalities": count, "sites": sites}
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
    lacking = [text for theme, text in (("research", f"at least {min_trials} open trials, or {rules['started_trials']} started in ten years,"), ("manufacturing", "a manufacturing record or US-registered site")) if theme not in found]
    if lacking:
        return {"band": None, "why": f"A band needs {' and '.join(lacking)}.", "themes": found}
    weights = rules["weights"]
    # A theme with no evidence is left out, not counted as zero.
    value = sum(weights[t] * x["step"] for t, x in found.items()) / sum(weights[t] for t in found)
    placed = step(round(value, 6), rules["cuts"])
    out = {"band": placed, "themes": found}
    # A band that a small change in the weights or cut-offs would move. Says which neighbour, never the value.
    for shift in (rules["near"], -rules["near"]):
        if (other := step(round(value + shift, 6), rules["cuts"])) != placed:
            out["near"] = other
    return out


def rests_on_searching(found: dict, evenly: dict) -> dict:
    """Mark a band that changes when only automated sources and official records in date count. Other searches by hand do not cover every country alike.

    A band marked here, or resting on trials started rather than trials open, is provisional: its evidence is in doubt.
    One that is only near a cut-off is borderline: its evidence holds, but a small change would move it.
    """
    if found["band"] is None:
        return found
    if found["band"] != evenly["band"]:
        found = found | {"without_searches": evenly["band"]}
    if "without_searches" in found or "started" in found["themes"]["research"]:
        return found | {"provisional": True}
    return found | {"borderline": True} if "near" in found else found
