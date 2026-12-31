"""The country profile: the same six questions for every country, answered by fixed rules.

Each answer has a status, a short form for the panel and full lines with their sources:
ok (enough data to describe), thin (some data, too little to describe) or none.
Nothing here feeds a tier, and countries are compared with an average, never ranked.
"""
from __future__ import annotations

from collections import Counter

TIER_ORDER = ("T1", "T2", "T3")
WORLD = "average for all countries' trial listings"


def average(countries: dict) -> dict:
    """Shares over every country's listings pooled, so a trial in ten countries counts ten times, as it does in theirs."""
    started = [sum(year) for year in zip(*(c["trends"]["started"] for c in countries.values() if "trends" in c))]
    people = sum(c["population"]["value"] for c in countries.values() if "population" in c)
    listed = sum(c["trials"]["total"] for c in countries.values() if "population" in c and "trials" in c)
    total, industry, groups = 0, 0, {"phase": Counter(), "area": Counter(), "modality": Counter()}
    for c in countries.values():
        t = c.get("trials")
        if not t:
            continue
        total += t["total"]
        industry += t["industry"]
        for g, counts in groups.items():
            counts.update(t[g])
    share = lambda n: round(n / total, 5) if total else 0  # noqa: E731
    return {"industry": share(industry), "trend": round(trend(started) or 0, 3), "per_million": round(listed / people * 1e6, 2) if people else 0} | {g: {k: share(n) for k, n in sorted(counts.items())} for g, counts in groups.items()}


def per_million(c: dict) -> float | None:
    people = c.get("population", {}).get("value")
    return c["trials"]["total"] / people * 1e6 if people and c.get("trials") else None


def trend(started: list[int]) -> float | None:
    """The last three years against the first three, so one odd year does not make a trend."""
    first = sum(started[:3])
    return sum(started[-3:]) / first if first else None


def change(ratio: float) -> tuple[str, str]:
    """The comparison and the word that follows it: "17% fewer", "than"."""
    if ratio >= 2:
        return f"{ratio:.1f} times as many", "as"
    if abs(ratio - 1) < 0.05:
        return "about as many", "as"
    return f"{abs(ratio - 1):.0%} {'more' if ratio > 1 else 'fewer'}", "than"


def trend_line(c: dict, avg: dict, years: list[int], rules: dict) -> list[tuple[str, list[str]]]:
    started = c.get("trends", {}).get("started")
    if not started or not years:
        return []
    if sum(started[:3]) < rules["min_trials"]:
        return [(f"{plural(sum(started), 'trial')} started here from {years[0]} to {years[-1]}. A trend needs at least {rules['min_trials']} in the first three years.", ["ctgov"])]
    amount, than = change(trend(started))
    return [(f"{plural(started[-1], 'trial')} started here in {years[-1]}. {amount[0].upper() + amount[1:]} started from {years[-3]} to {years[-1]} {than} from {years[0]} to {years[2]}. "
             f"Pooled over all countries, the same comparison gives {change(avg['trend'])[0]}.", ["ctgov"])]


def standouts(trials: dict, avg: dict, rules: dict) -> list[dict]:
    """Areas and modalities whose share of a country's trials is well above the average share."""
    out = []
    if trials["total"] < rules["min_trials"]:
        return out
    for group in ("area", "modality"):
        for key, n in trials[group].items():
            usual = avg[group].get(key)
            times = n / trials["total"] / usual if usual else 0
            if n >= rules["standout_trials"] and times >= rules["standout_times"]:
                out.append({"group": group, "key": key, "trials": n, "share": n / trials["total"], "times": round(times, 1)})
    return sorted(out, key=lambda s: -s["times"])


def pct(x: float) -> str:
    return f"{x:.1%}" if 0 < x < 0.1 else f"{x:.0%}"


def plural(n: int, word: str) -> str:
    return f"{n:,} {word}{'' if n == 1 else 's'}"


def join(items: list[str]) -> str:
    comma = "," if any(" and " in i for i in items) else ""  # labels such as "metabolic and endocrine"
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])}{comma} and {items[-1]}"


def low(label: str) -> str:
    """Lower-cases an ordinary first word, but leaves mRNA, mAbs and the like alone."""
    first = label.split()[0]
    return label if any(ch.isupper() for ch in first[1:]) else label[0].lower() + label[1:]


def regulator(c: dict) -> dict:
    if not c["regulatory"]:
        return {"status": "none", "short": "On neither WHO list.", "lines": [
            ("On neither WHO list (WHO-Listed Authorities, or maturity levels 3 and 4). WHO lists only the regulators it has assessed or designated, so this is not a finding that the regulator is weak.", ["who_wla", "who_ml"])]}
    lines = []
    for r in c["regulatory"]:
        scope = join([low(s) for s in r["scope"].split("; ")])
        rating = "is a WHO-Listed Authority" if r["status"] == "WLA" else f"is at WHO maturity level {r['status'][2:]}"
        lines.append((f"{r['authority']} {rating} for {scope}.", [r["source_id"]]))
    return {"status": "ok", "short": " ".join(text for text, _ in lines), "lines": lines}


def research(c: dict, avg: dict, rules: dict, years: list[int] = ()) -> dict:
    t, lines = c.get("trials") or {"total": 0}, []
    n = t["total"]
    if not n:
        status, short = "none", "No open drug or biologic trials listed."
        lines.append(("No open drug or biologic trials listed on ClinicalTrials.gov.", ["ctgov"]))
    elif n < rules["min_trials"]:
        status, short = "thin", f"{plural(n, 'open trial')}, too few for percentages."
        lines.append((f"{plural(n, 'open drug or biologic trial')} list{'s' * (n == 1)} a site here. Percentages need at least {rules['min_trials']}.", ["ctgov"]))
    else:
        share, usual = t["industry"] / n, avg["industry"]
        leads = "Industry leads most of them" if share > 0.5 else "Universities, hospitals, public bodies and other non-industry sponsors lead most of them" if share < 0.5 else "Industry leads half of them"
        status, short = "ok", f"{n:,} open drug and biologic trials, {pct(share)} led by industry (average {pct(usual)})."
        lines.append((f"{n:,} open drug and biologic trials list a site here, and {t['recruiting']:,} are recruiting.", ["ctgov"]))
        if rate := per_million(c):
            lines.append((f"That is {rate:,.1f} open trials per million people. Pooled over all countries it is {avg['per_million']:,.1f}.", ["ctgov", "wb_population"]))
        lines.append((f"{leads}: {pct(share)} are industry-led, against {pct(usual)} on {WORLD}.", ["ctgov"]))
        early = lambda p: p.get("PHASE1", 0) + p.get("EARLY_PHASE1", 0)  # noqa: E731
        lines.append((f"{pct(early(t['phase']) / n)} are in phase 1 or earlier (average {pct(early(avg['phase']))}) and "
                      f"{pct(t['phase'].get('PHASE3', 0) / n)} are in phase 3 (average {pct(avg['phase'].get('PHASE3', 0))}).", ["ctgov"]))
    lines += trend_line(c, avg, years, rules)
    if c.get("openalex", {}).get("total"):
        lines.append((f"{plural(c['openalex']['total'], 'research article')} in any field over the last 24 months {'has' if c['openalex']['total'] == 1 else 'have'} an author here. This is research output, not clinical or manufacturing activity.", ["openalex"]))
    return {"status": status, "short": short, "lines": lines}


def focus(c: dict, avg: dict, tax: dict, rules: dict) -> dict:
    t = c.get("trials") or {"total": 0}
    if t["total"] < rules["min_trials"]:
        text = f"Too few trials to say: this needs at least {rules['min_trials']}."
        return {"status": "thin" if t["total"] else "none", "short": text, "lines": [(text, ["ctgov"])]}
    found = standouts(t, avg, rules)
    if not found:
        return {"status": "ok", "short": "Nothing stands out from the average.", "lines": [
            (f"No area or modality has {rules['standout_trials']} trials and {rules['standout_times']} times its average share.", ["ctgov"])]}
    name = lambda s: tax["areas" if s["group"] == "area" else "modalities"][s["key"]]["label"]  # noqa: E731
    lines = [(f"{name(s)}: {s['trials']:,} trials, {pct(s['share'])} of those here against an average of {pct(avg[s['group']][s['key']])}. That is {s['times']} times the average share.", ["ctgov"]) for s in found]
    more = f", and {len(found) - 3} more" if len(found) > 3 else ""
    return {"status": "ok", "short": "; ".join(f"{name(s)} ({s['times']} times the average share)" for s in found[:3]) + more + ".", "lines": lines}


def by_tier(cells: dict, tax: dict, dimension: str) -> list[tuple[str, list[str]]]:
    items, axes = (tax["modalities"], tax["modality_axes"]) if dimension == "modality" else (tax["areas"], tax["treatment_axes"])
    lines = []
    for axis, axis_label in axes.items():
        for tier in TIER_ORDER:
            hit = {k.split("/")[1]: x for k, x in cells.items() if k.startswith(dimension + "/") and k.endswith("/" + axis) and x["tier"] == tier}
            if hit:
                sources = sorted({e["source_id"] for x in hit.values() for e in x["evidence"]})
                lines.append((f"{axis_label}, {tax['tiers'][tier]['label'].lower()}: {join([low(items[i]['label']) for i in items if i in hit])}.", sources))
    empty = [f"{low(items[k.split('/')[1]]['label'])}, {axes[k.split('/')[2]]}" for k, x in cells.items() if k.startswith(dimension + "/") and x["tier"] == "T0"]
    if empty:
        lines.append((f"No public evidence, after a search: {'; '.join(empty)}. This is not proof of absence.", []))
    return lines


def own(c: dict) -> dict:
    return {k: x for k, x in c.get("cells", {}).items() if not x.get("shared")}


def covered(cells: dict, dimension: str) -> set[str]:
    return {k.split("/")[1] for k, x in cells.items() if k.startswith(dimension + "/") and x["evidence"]}


def manufacturing(c: dict, tax: dict) -> dict:
    cells, sites = own(c), c.get("decrs", {}).get("sites", 0)
    lines, items = by_tier(cells, tax, "modality"), covered(cells, "modality")
    if sites:
        lines.append((f"{plural(sites, 'site')} registered with FDA to supply the US with human or animal drugs. Registration is not approval and shows no modality.", ["fda_decrs"]))
    short = []
    if items:
        official = {k.split("/")[1] for k, x in cells.items() if k.startswith("modality/") and x["tier"] == "T1"}
        names = [low(m["label"]) for k, m in tax["modalities"].items() if k in official]
        rest = len(items - official)
        if names:
            short.append(f"Official records for {join(names)}." + (f" Weaker evidence for {rest} more." if rest else ""))
        else:
            short.append(f"Weaker evidence for {rest} {'modality' if rest == 1 else 'modalities'}, no official record.")
    if sites:
        short.append(f"{plural(sites, 'US-registered site')}.")
    if not items and not sites:
        lines.append(("No manufacturing record here yet. Anything not listed as searched has not been assessed.", []))
        short.append("No record yet.")
    return {"status": "ok" if items or sites else "none", "short": " ".join(short), "lines": lines}


def treatment(c: dict, tax: dict, ema: dict | None) -> dict:
    cells = own(c)
    lines, items = by_tier(cells, tax, "treatment"), covered(cells, "treatment")
    weak = "" if any(x["tier"] in ("T1", "T2") for k, x in cells.items() if k.startswith("treatment/")) else ", low-confidence signals only"
    short = f"Evidence for {len(items)} of {len(tax['areas'])} disease areas{weak}." if items else ""
    if ema:
        lines.append((f"Approved, EU-wide: EMA lists {ema['total']:,} centrally authorised medicines, valid in all 30 EU and EEA countries. This says nothing about local availability.", ["ema_medicines"]))
        short = f"{short} EU-wide approvals apply.".strip()
    if not lines or not (items or ema):
        lines.append(("No treatment record here yet. Anything not listed as searched has not been assessed.", []))
    if c.get("uhc"):
        lines.append((f"Context: WHO's service coverage index is {c['uhc']['value']} out of 100 ({c['uhc']['year']}).", ["who_uhc"]))
    return {"status": "ok" if items or ema else "none", "short": short or "No record yet.", "lines": lines}


def certainty(c: dict, tax: dict) -> dict:
    cells = {k: x for k, x in own(c).items() if x["evidence"]}
    size = len(tax["modalities"]) * len(tax["modality_axes"]) + len(tax["areas"]) * len(tax["treatment_axes"])
    if not cells:
        return {"status": "none", "short": "No manufacturing or treatment records of its own yet.", "lines": [
            (f"None of the {size} manufacturing and treatment entries has a record particular to this country yet.", [])]}
    tiers = Counter(x["tier"] for x in cells.values())
    records = [e for x in cells.values() for e in x["evidence"]]
    dates = sorted(e["record_date"] for e in records if e["record_date"])
    said = ", ".join([f"{tax['tiers'][t]['label'].lower()} {tiers[t]}" for t in TIER_ORDER if tiers[t]])
    lines = [(f"{len(cells)} of {size} manufacturing and treatment entries have a record: {said}. The rest have not been assessed, or a search found nothing.", [])]
    sources = len({e["source_id"] for e in records})
    text = f"They rest on {plural(len(records), 'record')} from {plural(sources, 'source')}"
    if dates:
        text += f", dated {dates[0][:4]}" + (f" to {dates[-1][:4]}" if dates[-1][:4] != dates[0][:4] else "")
    old = sum(e["lapsed"] for e in records)
    lines.append((f"{text}. {f'{old} of them ' + ('is' if old == 1 else 'are') if old else 'None is'} past shelf life.", []))
    checked = sum(bool(e["reviewed_on"]) for e in records)
    lines.append((f"{checked or 'None'} of the records {'has' if checked < 2 else 'have'} been checked by a person.", []))
    return {"status": "ok", "short": f"{len(cells)} of {size} entries have a record: {said}.", "lines": lines}


def profile(c: dict, avg: dict, tax: dict, ema: dict | None = None, years: list[int] = ()) -> dict:
    rules = tax["profile_rules"] | {"min_trials": tax["coverage_min_trials"]}
    answers = {
        "regulator": regulator(c), "research": research(c, avg, rules, years), "focus": focus(c, avg, tax, rules),
        "manufacturing": manufacturing(c, tax), "treatment": treatment(c, tax, ema), "certainty": certainty(c, tax),
    }
    answers["focus"]["standouts"] = [f"{s['group']}/{s['key']}" for s in standouts(c["trials"], avg, rules)] if c.get("trials") else []
    return {q: a | {"lines": [{"text": text, "sources": s} for text, s in a["lines"]]} for q, a in answers.items()}
