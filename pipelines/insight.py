"""The country profile: the same seven questions for every country, answered by fixed rules.

Each answer has a status, one headline with a one-line note for the panel, and full lines with their sources:
ok (enough data to describe), thin (some data, too little to describe) or none.
Nothing here feeds a tier, and a country is compared with the typical one in its region, never ranked.
"""
from __future__ import annotations

from collections import Counter
from math import log, sqrt
from statistics import median

TIER_ORDER = ("T1", "T2", "T3")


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


def early(phase: dict) -> float:
    return phase.get("PHASE1", 0) + phase.get("EARLY_PHASE1", 0)


def rates(c: dict, rules: dict) -> dict:
    """The rates a country has enough trials for."""
    t, started, out = c.get("trials") or {"total": 0}, c.get("trends", {}).get("started") or [], {}
    if t["total"] >= rules["min_trials"]:
        out = {"industry": t["industry"] / t["total"], "early": early(t["phase"]) / t["total"], "phase3": t["phase"].get("PHASE3", 0) / t["total"]}
        if "home" in t:
            out["home"] = t["home"] / t["total"]
        if rate := per_million(c):
            out["per_million"] = rate
    if sum(started[:3]) >= rules["min_trials"]:
        out["trend"] = trend(started)
    return out


def typical(countries: dict, rules: dict) -> dict:
    """The middle country's rates, in each region, in each income group and worldwide. Every country counts once, however many trials it has."""
    groups = {"": []}
    for c in countries.values():
        r = rates(c, rules)
        for name in {"", c.get("region") or "", c.get("income", {}).get("group", "")}:
            groups.setdefault(name, []).append(r)
    out = {}
    for name, members in groups.items():
        for metric in ("industry", "early", "phase3", "home", "per_million", "trend"):
            values = [r[metric] for r in members if metric in r]
            if len(values) >= (1 if name == "" else rules["region_countries"]):
                out.setdefault(name, {})[metric] = {"value": round(median(values), 4), "countries": len(values)}
    enough = [c for c in countries.values() if (c.get("trials") or {"total": 0})["total"] >= rules["min_trials"]]
    for name in out:
        mine = [c["trials"] for c in enough if name in ("", c.get("region"), c.get("income", {}).get("group"))]
        if len(mine) >= (1 if name == "" else rules["region_countries"]):
            out[name]["shares"] = {f"{g}/{k}": round(median(t[g].get(k, 0) / t["total"] for t in mine), 4)
                                   for g in ("area", "modality") for k in sorted(set().union(*(t[g] for t in mine)))}
    return out


def spread(countries: dict, rules: dict) -> dict[str, dict]:
    """Each country's own rates, for the strips that set one country beside the others. Never combined, and no order is given."""
    out = {}
    for iso3, c in countries.items():
        r = {k: v for k, v in rates(c, rules).items() if k in ("per_million", "industry", "home", "trend") and v is not None}
        if "industry" in r:  # enough trials for a share
            out[iso3] = {k: round(v, 4) for k, v in (r | {"mab": c["trials"]["modality"].get("mab_mamm", 0) / c["trials"]["total"]}).items()}
    return out


def usual(typ: dict | None, c: dict, metric: str) -> tuple[float, str, int] | None:
    """What to compare a country with: its region where enough countries have the rate, otherwise the world."""
    for name, words in ((c.get("region"), "in this region"), ("", "worldwide")):
        if name is not None and (found := (typ or {}).get(name, {}).get(metric)):
            return found["value"], words, found["countries"]
    return None


def income_peers(c: dict, typ: dict | None) -> tuple[str, list[str]] | None:
    """The same rates for the typical country of similar income: trials per person differ more by income than by region."""
    group = c.get("income", {}).get("group")
    found = (typ or {}).get(group, {}) if group else {}
    if "per_million" not in found:
        return None
    rest = [f"{pct(found[k]['value'])} {words}" for k, words in (("industry", "led by industry"), ("home", "with sites only in that country")) if k in found]
    text = f"Among {found['per_million']['countries']} {group} countries, the typical one has {found['per_million']['value']:,.1f} open trials per million people"
    return f"{text}{f', with {join(rest)}' if rest else ''}.", ["ctgov", "wb_population", "wb_income"]


def change(ratio: float) -> tuple[str, str]:
    """The comparison and the word that follows it: "17% fewer", "than"."""
    if ratio >= 2:
        return f"{ratio:.1f} times as many", "as"
    if abs(ratio - 1) < 0.05:
        return "about as many", "as"
    return f"{abs(ratio - 1):.0%} {'more' if ratio > 1 else 'fewer'}", "than"


def clear(started: list[int]) -> bool:
    """Whether the change between the two windows is larger than chance alone would often give (two-sided, 5%), taking starts as independent counts."""
    a, b = sum(started[:3]), sum(started[-3:])
    return a > 0 and (b == 0 or abs(log(b / a)) >= 1.96 * sqrt(1 / a + 1 / b))


def split(c: dict, rules: dict) -> list[tuple[str, int, int, str]]:
    """Trials run only here and trials shared with other countries: starts in the first and last three years, and what changed.

    One pooled figure can hide two different stories, so each part is tested on its own.
    """
    started, home = c.get("trends", {}).get("started") or [], c.get("trends", {}).get("home")
    out = []
    for label, counts in (("only here", home), ("shared", [a - b for a, b in zip(started, home)])) if home else ():
        a, b = sum(counts[:3]), sum(counts[-3:])
        out.append((label, a, b, "too few to compare" if a < rules["min_trials"] else signed(b / a) if clear(counts) else "no clear change"))
    return out


def signed(ratio: float) -> str:
    return "no change" if abs(ratio - 1) < 0.005 else f"{ratio - 1:+.0%}".replace("-", "\u2212")


def reasons(c: dict, rules: dict) -> list[dict]:
    """The published reasons whose change the data still shows, and shows clearly."""
    started = c.get("trends", {}).get("started") or []
    if sum(started[:3]) < rules["min_trials"]:
        return []
    seen = {"all": trend(started)} if clear(started) else {}
    seen |= {name: b / a for name, a, b, said in split(c, rules) if said not in ("too few to compare", "no clear change")}
    return [r for r in c.get("reasons", []) if r["trials"] in seen and (seen[r["trials"]] > 1) == (r["direction"] == "rise")]


def trend_line(c: dict, typ: dict | None, years: list[int], rules: dict) -> list[tuple[str, list[str]]]:
    started = c.get("trends", {}).get("started")
    if not started or not years:
        return []
    if sum(started[:3]) < rules["min_trials"]:
        return [(f"{plural(sum(started), 'trial')} started here from {years[0]} to {years[-1]}. A trend needs at least {rules['min_trials']} in the first three years.", ["ctgov"])]
    amount, than = change(trend(started))
    text = f"{plural(started[-1], 'trial')} started here in {years[-1]}. {amount[0].upper() + amount[1:]} started from {years[-3]} to {years[-1]} {than} from {years[0]} to {years[2]}."
    if not clear(started) and abs(trend(started) - 1) >= 0.05:
        text += " With this few trials, chance alone could explain that difference."
    if ref := usual(typ, c, "trend"):
        text += f" For the typical country {ref[1]} the same comparison gives {change(ref[0])[0]}."
    lines = [(text, ["ctgov"])]
    if parts := split(c, rules):
        (_, a, b, own_change), (_, x, y, shared_change) = parts
        lines.append((f"Trials with sites only here went from {a:,} to {b:,} between those periods ({own_change}). Trials shared with other countries went from {x:,} to {y:,} ({shared_change}).", ["ctgov"]))
    return lines


def peer_shares(typ: dict | None, c: dict) -> tuple[dict, str]:
    """The typical country's share of each area and modality, in the region where enough countries have shares, otherwise worldwide."""
    for name, words in ((c.get("region"), "in this region"), ("", "worldwide")):
        if name is not None and (found := (typ or {}).get(name, {}).get("shares")):
            return found, words
    return {}, ""


def standouts(trials: dict, avg: dict, rules: dict, peers: dict | None = None) -> list[dict]:
    """Areas and modalities whose share of a country's trials is well above both the average share and the typical country's."""
    out = []
    if trials["total"] < rules["min_trials"]:
        return out
    for group in ("area", "modality"):
        for key, n in trials[group].items():
            usual = avg[group].get(key)
            times = n / trials["total"] / usual if usual else 0
            if n >= rules["standout_trials"] and times >= rules["standout_times"] and n / trials["total"] >= rules["standout_times"] * (peers or {}).get(f"{group}/{key}", 0):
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
    interim = c.get("transitional")
    if interim and not c["regulatory"]:
        return {"status": "ok", "headline": "On WHO's transitional list", "note": f"{interim['authority']}. Not yet a WHO-Listed Authority.", "lines": [
            (f"{interim['authority']} is on WHO's transitional list, which holds regulators WHO recognised under its earlier schemes. "
             "It is not a WHO-Listed Authority: that needs a further WHO evaluation. The list runs until 31 March 2027.", [interim["source_id"]]),
            ("Not on WHO's lists of WHO-Listed Authorities or of regulators at maturity level 3 or 4.", ["who_wla", "who_ml"])]}
    if not c["regulatory"]:
        return {"status": "none", "headline": "Not on a WHO list", "note": "That does not mean it is weak.", "lines": [
            ("On none of the WHO lists used here (WHO-Listed Authorities, maturity levels 3 and 4, or the transitional list). WHO lists only the regulators it has assessed or designated, so this is not a finding that the regulator is weak.", ["who_wla", "who_ml"])]}
    lines = []
    for r in c["regulatory"]:
        scope = join([low(s) for s in r["scope"].split("; ")])
        rating = "is a WHO-Listed Authority" if r["status"] == "WLA" else f"is at WHO maturity level {r['status'][2:]}"
        lines.append((f"{r['authority']} {rating} for {scope}.", [r["source_id"]]))
    if interim:
        lines.append((f"{interim['authority']} is also on WHO's transitional list, which holds regulators recognised under earlier WHO schemes until they are evaluated.", [interim["source_id"]]))
    top = min(c["regulatory"], key=lambda r: ("WLA", "ML4", "ML3").index(r["status"]))
    scopes = join([low(s) for s in top["scope"].split("; ")])
    return {"status": "ok", "headline": "WHO-Listed Authority" if top["status"] == "WLA" else f"WHO maturity level {top['status'][2:]}",
            "note": f"{top['authority']}, for {scopes}.", "lines": lines}


def research(c: dict, typ: dict | None, rules: dict) -> dict:
    t, lines = c.get("trials") or {"total": 0}, []
    n = t["total"]
    if not n:
        status, headline, note = "none", "No open trials listed", "Drug and biologic trials only."
        lines.append(("No open drug or biologic trials listed on ClinicalTrials.gov.", ["ctgov"]))
    elif n < rules["min_trials"]:
        status, headline, note = "thin", plural(n, "open trial"), "Too few for percentages."
        lines.append((f"{plural(n, 'open drug or biologic trial')} list{'s' * (n == 1)} a site here. Percentages need at least {rules['min_trials']}.", ["ctgov"]))
    else:
        share = t["industry"] / n
        against = lambda metric, show: f" (typical country {ref[1]}: {show(ref[0])})" if (ref := usual(typ, c, metric)) else ""  # noqa: E731
        ref = usual(typ, c, "industry")
        leads = "Industry leads most of them" if share > 0.5 else "Universities, hospitals, public bodies and other non-industry sponsors lead most of them" if share < 0.5 else "Industry leads half of them"
        status, headline, note = "ok", plural(n, "open trial"), f"{pct(share)} led by industry." + (f" Typical country {ref[1]}: {pct(ref[0])}." if ref else "")
        lines.append((f"{n:,} open drug and biologic trials list a site here, and {t['recruiting']:,} are recruiting.", ["ctgov"]))
        if rate := per_million(c):
            lines.append((f"That is {rate:,.1f} open trials per million people{against('per_million', '{:,.1f}'.format)}.", ["ctgov", "wb_population"]))
        lines.append((f"{leads}: {pct(share)} are industry-led{against('industry', pct)}.", ["ctgov"]))
        lines.append((f"{pct(early(t['phase']) / n)} are in phase 1 or earlier{against('early', pct)} and "
                      f"{pct(t['phase'].get('PHASE3', 0) / n)} are in phase 3{against('phase3', pct)}.", ["ctgov"]))
        if "home" in t:
            lines.append((f"{pct(t['home'] / n)} have sites only here{against('home', pct)}. The rest also run in other countries, so they show that sponsors include this country, not that they are led from it.", ["ctgov"]))
        if ref:
            lines.append((f"The typical country is the middle one of the {ref[2]} {ref[1]} with at least {rules['min_trials']} open trials.", ["ctgov"]))
        if peers := income_peers(c, typ):
            lines.append(peers)
    if c.get("openalex", {}).get("total"):
        lines.append((f"{plural(c['openalex']['total'], 'research article')} in any field over the last 24 months {'has' if c['openalex']['total'] == 1 else 'have'} an author here. This is research output, not clinical or manufacturing activity.", ["openalex"]))
    if extra := (c.get("ctis") or {}).get("extra"):
        lines.append((f"The EU's register lists {plural(extra, 'more open trial')} authorised here that ClinicalTrials.gov does not seem to list here. {'It is' if extra == 1 else 'They are'} not in the figures above, because other regions have no matching source.", ["ctis"]))
    if other := (c.get("published_trials") or {}).get("total"):
        lines.append((f"Papers from the last 24 months report {plural(other, 'medicine trial')} placed here and registered on another register, not ClinicalTrials.gov. {'It is' if other == 1 else 'They are'} not in the figures above, and trials still running or never published do not show.", ["epmc_trials"]))
    return {"status": status, "headline": headline, "note": note, "lines": lines}


def direction(c: dict, typ: dict | None, rules: dict, years: list[int]) -> dict:
    out = registry_direction(c, typ, rules, years)
    if u := c.get("umin"):
        out["lines"] = [*out["lines"], (f"Japan's own UMIN register lists {u['total']:,} more medicine trials started in ten years that we did not find on ClinicalTrials.gov: {sum(u['started'][:3]):,} in the first three years and "
                                        f"{sum(u['started'][-3:]):,} in the last three. Since 2018 many trials must use another register, which is not counted here, so this fall is partly a move. They are not in the figures above.", ["umin"])]
    if a := c.get("anzctr"):
        out["lines"] = [*out["lines"], (f"The Australian New Zealand register lists {a['total']:,} more medicine trials here that we did not find on ClinicalTrials.gov, started in ten years: {sum(a['started'][:3]):,} in the first three years and "
                                        f"{sum(a['started'][-3:]):,} in the last three. They are not in the figures above, because few countries have a matching source.", ["anzctr"])]
    if found := (c.get("korea_trials") or {}).get("years"):
        first, last = min(found), max(found)
        out["lines"] = [*out["lines"], (f"South Korea's regulator approved {found[last]['trials']:,} medicine trials in {last} and {found[first]['trials']:,} in {first}, not counting studies that test a copy of a medicine against the original. "
                                        f"Those developed in South Korea went from {found[first]['home']:,} to {found[last]['home']:,}. Many are also in the figures above, so do not add the two.", ["mfds_trials"])]
    return out


def registry_direction(c: dict, typ: dict | None, rules: dict, years: list[int]) -> dict:
    lines, started = trend_line(c, typ, years, rules), c.get("trends", {}).get("started") or []
    if not lines:
        return {"status": "none", "headline": "No trials to compare", "note": "None started in the years covered.", "lines": [
            ("No drug or biologic trial with a site here started in the years covered.", ["ctgov"])]}
    if sum(started[:3]) < rules["min_trials"]:
        return {"status": "thin", "headline": "Too few trials", "note": f"{plural(sum(started), 'trial')} started in ten years.", "lines": lines}
    sure, parts = clear(started), split(c, rules)
    if parts:
        tail = f" Sites only here: {parts[0][3]}. Shared with other countries: {parts[1][3]}."
    else:
        tail = f" Typical country {ref[1]}: {signed(ref[0])}." if (ref := usual(typ, c, "trend")) else ""
    return {"status": "ok", "headline": f"{signed(trend(started))} trial starts" if sure else "No clear change", "lines": lines,
            "note": ("" if sure else f"{signed(trend(started)).capitalize()}, which chance could explain. ") + f"{years[-3]} to {years[-1]} against {years[0]} to {years[2]}." + tail}


def focus(c: dict, avg: dict, tax: dict, rules: dict, typ: dict | None = None) -> dict:
    t = c.get("trials") or {"total": 0}
    if t["total"] < rules["min_trials"]:
        text = f"Too few trials to say: this needs at least {rules['min_trials']}."
        return {"status": "thin" if t["total"] else "none", "headline": "Too few trials", "note": f"Needs at least {rules['min_trials']}.", "lines": [(text, ["ctgov"])]}
    peers, where = peer_shares(typ, c)
    found = standouts(t, avg, rules, peers)
    if not found:
        return {"status": "ok", "headline": "Broad mix", "note": "No area or modality is far above what is usual.", "lines": [
            (f"No area or modality has {rules['standout_trials']} trials and {rules['standout_times']} times its usual share, both worldwide and against the typical country{f' {where}' if where == 'in this region' else ''}.", ["ctgov"])]}
    name = lambda s: tax["areas" if s["group"] == "area" else "modalities"][s["key"]]["label"]  # noqa: E731
    against = lambda s: f" The typical country {where}: {pct(peers.get(f'{s["group"]}/{s["key"]}', 0))}." if where else ""  # noqa: E731
    lines = [(f"{name(s)}: {s['trials']:,} trials, {pct(s['share'])} of those here against {pct(avg[s['group']][s['key']])} of all trials worldwide. That is {s['times']} times the usual share.{against(s)}", ["ctgov"]) for s in found]
    more = f" {len(found) - 1} more stand{'s' if len(found) == 2 else ''} out." if len(found) > 1 else ""
    return {"status": "ok", "headline": name(found[0]), "note": f"{found[0]['times']} times its usual share of trials worldwide.{more}", "lines": lines}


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
    official = {k.split("/")[1] for k, x in cells.items() if k.startswith("modality/") and x["tier"] == "T1"}
    names = [low(m["label"]) for k, m in tax["modalities"].items() if k in official]
    note = f"{plural(sites, 'site')} registered to supply the US." if sites else ""
    if items:
        headline = f"Evidence for {len(items)} of {len(tax['modalities'])} modalities"
        note = f"{f"{len(names)} {'has' if len(names) == 1 else 'have'} an official record" if names else 'None has an official record'}. {note}".strip()
    elif sites:
        headline = "Sites only, no modality"
    else:
        lines.append(("No manufacturing record here yet. Anything not listed as searched has not been assessed.", []))
        headline, note = "No record yet", "A gap in this site, not a finding."
    return {"status": "ok" if items or sites else "none", "headline": headline, "note": note, "lines": lines}


def access_parts(c: dict, tax: dict, ema: dict | None, cells: dict, current: dict) -> list[dict]:
    """Approved, available and deliverable, each on its own. What was never collected says so, so it cannot read as a low count."""
    out, of = [], len(tax["areas"])
    for axis, label in tax["treatment_axes"].items():
        mine = {k: x for k, x in cells.items() if k.startswith("treatment/") and k.endswith(f"/{axis}")}
        now, held = sum(k in current for k in mine), sum(bool(x["evidence"]) for x in mine.values())
        home, us = c.get("approvals"), c.get("fda_approvals")
        if axis == "approved" and (home or us):
            short, text = "national list", f"{(home or us)['total']:,} medicines listed by {home['regulator'] if home else 'FDA'}"
        elif axis == "approved" and ema:
            short, text = "EU-wide list", f"{ema['total']:,} medicines on EMA’s EU-wide list"
        elif now:
            short, text = f"{now} of {of} areas", f"Current records in {now} of {of} disease areas" + (f", older ones in {held - now} more" if held > now else "")
        elif held:
            short, text = "older records", f"Older records only, in {held} of {of} disease areas"
        elif mine:
            short, text = "searched, none found", "Searched, no public evidence found"
        else:
            short, text = "not collected", "No approval list collected for this country yet" if axis == "approved" else "Not assessed yet"
        out.append({"label": label, "short": short, "text": text})
    return out


def treatment(c: dict, tax: dict, ema: dict | None) -> dict:
    cells = own(c)
    lines, items = by_tier(cells, tax, "treatment"), covered(cells, "treatment")
    current = {k: x for k, x in cells.items() if any(e["record_date"] and not e.get("lapsed") for e in x["evidence"])}  # undated is not current
    fresh = covered(current, "treatment")
    old = items - fresh
    aged = [e for k, x in cells.items() if k.startswith("treatment/") and k.split("/")[1] in old for e in x["evidence"]]
    survey = [e["record_date"][:4] for e in aged if e["source_id"] == "who_ncd"]
    mostly = f"{'from' if len(survey) == len(aged) else 'including'} WHO's {min(survey)} survey of governments" if survey else "undated or past their shelf life"
    if items:
        said = f"Current records cover {len(fresh)} of {len(tax['areas'])} disease areas."
        if old:
            said += f" {len(old)} more {'rests' if len(old) == 1 else 'rest'} only on older records, {mostly}. Treat those as a picture of that time, not of today."
        lines.insert(0, (said, sorted({e["source_id"] for k, x in cells.items() if k.startswith("treatment/") for e in x["evidence"]})))
    studies = {e["record_url"]: e for k, x in cells.items() if k.startswith("treatment/") for e in x["evidence"] if "years" in e}
    if studies:
        known = [e for e in studies.values() if e["years"]]
        late = sum(bool(e["years"][1]) and int(e["record_date"][:4] or 0) - e["years"][1] >= 5 for e in known)
        text = f"{len(studies)} of the records {'is a published study' if len(studies) == 1 else 'are published studies'}, dated by when they came out. The summaries give the years covered for {len(known) if known else 'none'} of them"
        lines.append((text + (f", and {late} of those cover{'s' if late == 1 else ''} nothing from the five years before publication" if late else "") + ".", []))
    if ema:
        lines.append((f"Approved, EU-wide: EMA lists {ema['total']:,} centrally authorised medicines, valid in all 30 EU and EEA countries. This says nothing about local availability.", ["ema_medicines"]))
    if us := c.get("fda_approvals"):
        lines.append((f"Approved in the US: FDA lists {us['total']:,} prescription medicines, counting each active ingredient or combination once. {us['placed']:,} have a label that mentions one of these disease areas. "
                      "This says nothing about availability.", ["openfda_approvals"]))
    if (home := c.get("approvals")) and home.get("inferred"):
        lines.append((f"Approved nationally: {home['regulator']}'s lists since January 2014 cover {home['total']:,} active ingredients in single-ingredient products. {home['placed']:,} could be placed in one of these disease areas, inferred from the ingredient. "
                      "This says nothing about availability.", [home["source_id"]]))
    elif home and home.get("stated_use"):
        lines.append((f"Approved nationally: {home['regulator']} lists {home['total']:,} medicines with a new approval since April 2004, counting each active ingredient or combination once. {home['placed']:,} have a stated use in one of these disease areas. "
                      "This says nothing about availability.", [home["source_id"]]))
    elif home:
        lines.append((f"Approved nationally: {home['regulator']} lists {home['total']:,} medicines, counting each active ingredient or combination once. {home['placed']:,} have a medicine code that points to one of these disease areas. "
                      "This says nothing about availability.", [home["source_id"]]))
    if (jabs := c.get("fda_vaccines")) and (cgt := c.get("fda_cgt")):
        lines.append((f"FDA also lists {jabs['total']} licensed vaccines, some no longer sold, and {cgt['total']} approved cell and gene therapies. Some of the therapies are in the total above too, so do not add the figures up.", ["fda_vaccines", "fda_cgt"]))
    if not lines or not (items or ema):
        lines.append(("No treatment record here yet. Anything not listed as searched has not been assessed.", []))
    if c.get("uhc"):
        lines.append((f"Context: WHO's service coverage index is {c['uhc']['value']} out of 100 ({c['uhc']['year']}).", ["who_uhc"]))
    parts = access_parts(c, tax, ema, cells, current)
    # No single count: it mostly showed which approval lists this site had loaded.
    headline = "; ".join(f"{p['label'] if i == 0 else p['label'].lower()}: {p['short']}" for i, p in enumerate(parts)) if items or ema else "No record yet"
    return {"status": "ok" if fresh or (ema and not items) else "thin" if items else "none", "parts": parts if items or ema else [], "headline": headline,
            "note": "What this site holds, not how much patients can get." if items or ema else "A gap in this site, not a finding.", "lines": lines}


def stages(tax: dict, item: str) -> list[str]:
    """The stages a modality can have. An active ingredient has no drug product stage, and a finished medicine no drug substance stage."""
    return tax["modalities"][item].get("stages", list(tax["modality_axes"]))


def reliance(iso3: str, trade: dict, rules: dict) -> dict[str, dict]:
    """How much of each product group's imports comes from the largest supplier, in the latest year.

    `passes` marks a supplier whose own imports in the group are at least half its exports: it may pass on goods made elsewhere.
    A share describes one year of customs records. It is not a measure of risk, and countries are never ordered by it.
    """
    year, out = trade["years"][-1], {}

    def value(k: str, group: str, way: str) -> float:
        return trade["countries"].get(k, {}).get(group, {}).get(way, {}).get("years", {}).get(year, {"value": 0})["value"]

    for group in trade["countries"].get(iso3, {}):
        total = value(iso3, group, "imports")
        if total < rules["reliance_imports"]:
            continue
        flow = trade["countries"][iso3][group]["imports"]
        top, sold = flow["partners"][0], value(flow["partners"][0]["iso3"], group, "exports")
        out[group] = {"supplier": top["iso3"], "share": round(top["value"] / total, 4), "three": round(sum(p["value"] for p in flow["partners"][:3]) / total, 4),
                      "suppliers": flow["partner_count"], "passes": value(top["iso3"], group, "imports") >= rules["passes_on"] * sold}
    return out


def dependents(countries: dict, half: float) -> dict[str, dict]:
    """The same figures from the supplier's side: who takes at least half of a product group's imports from it. Importers are in order of name.

    Kept in the supplier's own file and never totalled, so nothing can order countries by it."""
    importers: dict[str, int] = {}
    out: dict[str, dict] = {}
    for iso3, c in sorted(countries.items(), key=lambda kv: kv[1]["name"]):
        for group, r in c.get("reliance", {}).items():
            importers[group] = importers.get(group, 0) + 1
            if r["share"] >= half:
                found = out.setdefault(r["supplier"], {}).setdefault(group, {"passes": r["passes"], "on": []})
                found["on"].append([iso3, r["share"]])
    for groups in out.values():
        for group, found in groups.items():
            found["of"] = importers[group]
    return out


SUPPORT = {"well": "Well supported", "partly": "Partly supported", "thin": "Thin"}


def support(c: dict, tax: dict, rules: dict, answers: dict) -> dict[str, tuple[str, str]]:
    """How far to trust each heading, with the reason. It rates the evidence, never the country. A heading with nothing to say gets no rating."""
    out, trials, cells = {}, (c.get("trials") or {"total": 0})["total"], own(c)
    said = lambda q: answers[q]["status"] != "none"  # noqa: E731
    if said("regulator"):
        out["regulator"] = ("well", "WHO publishes the list")
    if said("research"):
        out["research"] = ("well", "many trials, from one registry") if trials >= rules["well_trials"] else ("partly", "a modest number of trials") if trials >= rules["min_trials"] else ("thin", "few trials")
    if said("focus"):
        top = max((n for s in answers["focus"]["standouts"] if s.startswith("area/") for n in [c["trials"]["area"][s.split("/")[1]]]), default=0)
        out["focus"] = ("thin", "few trials") if trials < rules["min_trials"] else ("well", "many trials behind the largest area") if top >= rules["well_standout"] else ("partly", "keyword tags miss some trials")
    if said("trend"):
        started = c["trends"]["started"]
        out["trend"] = ("thin", "few trials") if sum(started[:3]) < rules["min_trials"] else ("well", "larger than chance would explain") if clear(started) else ("partly", "chance could explain the change")
    if said("manufacturing"):
        best: dict[str, str] = {}
        for k, x in cells.items():
            if k.startswith("modality/") and x["evidence"]:
                item = k.split("/")[1]
                best[item] = min(best.get(item, "T3"), x["tier"])
        firm = sum(t in ("T1", "T2") for t in best.values())
        out["manufacturing"] = ("thin", "no modality has more than a signal" if best else "site counts only") if not firm else ("well" if firm >= max(rules["well_modalities"], rules["well_share"] * len(best)) else "partly", f"{firm} of {plural(len(best), 'modality').replace('modalitys', 'modalities')} on record rest{'s' * (len(best) == 1)} on official or agreeing records")
    if said("treatment"):
        # Approval lists do not count: approval is not access.
        fresh = {k.split("/")[1]: max(x["tier"] in ("T1", "T2") for j, x in cells.items() if j.startswith(k.rsplit("/", 1)[0] + "/") and not j.endswith("/approved"))
                 for k, x in cells.items() if k.startswith("treatment/") and not k.endswith("/approved") and any(e["record_date"] and not e.get("lapsed") for e in x["evidence"])}
        need = rules["well_share"] * len(tax["areas"])
        level = "well" if sum(fresh.values()) >= need else "partly" if len(fresh) >= need else "thin"
        out["treatment"] = (level, f"current records on availability or delivery in {len(fresh)} of {len(tax['areas'])} disease areas")
    return out


def certainty(c: dict, tax: dict) -> dict:
    cells = {k: x for k, x in own(c).items() if x["evidence"]}
    size = sum(len(stages(tax, m)) for m in tax["modalities"]) + len(tax["areas"]) * len(tax["treatment_axes"])
    if not cells:
        return {"status": "none", "headline": f"Records on 0 of {size} topics", "note": "Nothing on manufacturing or treatment of its own yet.", "lines": [
            (f"None of the {size} manufacturing and treatment entries has a record particular to this country yet.", [])]}
    tiers = Counter(x["tier"] for x in cells.values())
    records = [e for x in cells.values() for e in x["evidence"]]
    dates = sorted(e["record_date"] for e in records if e["record_date"])
    said = ", ".join([f"{tax['tiers'][t]['label'].lower()} {tiers[t]}" for t in TIER_ORDER if tiers[t]])
    plain = {"T1": "with an official record", "T2": "likely", "T3": "with a weak signal only"}
    short = ", ".join(f"{tiers[t]} {plain[t]}" for t in TIER_ORDER if tiers[t])
    lines = [(f"A topic is one modality at one stage, or one disease area and one question about access. {len(cells)} of {size} have a record: {said}. The rest have not been assessed, or a search found nothing.", [])]
    sources = len({e["source_id"] for e in records})
    text = f"They rest on {plural(len(records), 'record')} from {plural(sources, 'source')}"
    if dates:
        text += f", dated {dates[0][:4]}" + (f" to {dates[-1][:4]}" if dates[-1][:4] != dates[0][:4] else "")
    old = sum(e["lapsed"] for e in records)
    lines.append((f"{text}. {f'{old} of them ' + ('is' if old == 1 else 'are') if old else 'None is'} past shelf life.", []))
    checked = sum(bool(e["reviewed_on"]) for e in records)
    lines.append((f"{checked or 'None'} of the records {'has' if checked < 2 else 'have'} been checked by a person.", []))
    return {"status": "ok", "headline": f"Records on {len(cells)} of {size} topics", "note": f"{short}.", "lines": lines}


def overall(a: dict, rated: dict[str, tuple[str, str]], tax: dict) -> dict:
    """The last heading sums up the ratings above it. The topic counts move into its lines."""
    heads = [q for q in tax["profile_headings"] if q != "certainty"]
    names = lambda level: join([low(tax["profile_headings"][q]) for q in heads if rated.get(q, ("",))[0] == level])  # noqa: E731
    well = sum(level == "well" for level, _ in rated.values())
    rest = [f"{SUPPORT[level]}: {names(level)}." for level in ("partly", "thin") if any(x[0] == level for x in rated.values())]
    empty = [low(tax["profile_headings"][q]) for q in heads if q not in rated]
    note = " ".join(rest + ([f"Nothing held: {join(empty)}."] if empty else [])) or "Every heading is well supported."
    lines = [(f"{tax['profile_headings'][q]}: {SUPPORT[rated[q][0]].lower()}, {rated[q][1]}.", []) for q in heads if q in rated]
    return {"status": "ok" if well else "thin" if rated else "none", "well": well, "headline": f"{well} of {len(heads)} headings well supported", "note": note, "lines": lines + a["lines"]}


def profile(c: dict, avg: dict, tax: dict, ema: dict | None = None, years: list[int] = (), typ: dict | None = None) -> dict:
    rules = tax["profile_rules"] | {"min_trials": tax["coverage_min_trials"]}
    answers = {
        "regulator": regulator(c), "research": research(c, typ, rules), "focus": focus(c, avg, tax, rules, typ),
        "trend": direction(c, typ, rules, years) | {"reasons": reasons(c, rules)},
        "manufacturing": manufacturing(c, tax), "treatment": treatment(c, tax, ema), "certainty": certainty(c, tax),
    }
    answers["focus"]["standouts"] = [f"{s['group']}/{s['key']}" for s in standouts(c["trials"], avg, rules, peer_shares(typ, c)[0])] if c.get("trials") else []
    rated = support(c, tax, rules, answers)
    for q, (level, why) in rated.items():
        answers[q] |= {"support": level, "why": why}
    answers["certainty"] = overall(answers["certainty"], rated, tax)
    return {q: a | {"lines": [{"text": text, "sources": s} for text, s in a["lines"]]} for q, a in answers.items()}


def the(name: str) -> str:
    """Country names that take an article inside a sentence."""
    return f"the {name}" if name.startswith(("United ", "Netherlands", "Philippines", "Bahamas", "Maldives", "Gambia", "Comoros", "Dominican Republic", "Central African")) else name


def times(x: float) -> str:
    return f"{x:,.1f}" if x < 9.95 else f"{x:,.0f}"


def some(items: list[str], most: int = 3) -> str:
    return join(items) if len(items) <= most + 1 else f"{', '.join(items[:most])} and {len(items) - most} more"


STAGE_WORDS = (("commercial_ds", "commercial drug substance"), ("commercial_dp", "commercial drug product"))


def official(countries: dict, tax: dict) -> dict[str, dict[str, int]]:
    """How many countries have an official record of each modality at each commercial stage, so a summary can start with the unusual."""
    return {axis: {m: sum(own(c).get(f"modality/{m}/{axis}", {}).get("tier") == "T1" for c in countries.values()) for m in tax["modalities"]} for axis, _ in STAGE_WORDS}


def makes(c: dict, tax: dict, usual: dict | None = None) -> tuple[str, list[str]]:
    cells = own(c)
    # Small molecules last: many countries have them, so they say least about this one.
    order = sorted(tax["modalities"], key=lambda m: m.startswith("sm_"))
    for axis, words in STAGE_WORDS:
        held = [m for m in order if cells.get(f"modality/{m}/{axis}", {}).get("tier") == "T1"]
        if held:
            sources = {e["source_id"] for m in held for e in cells[f"modality/{m}/{axis}"]["evidence"]}
            names = [low(tax["modalities"][m]["label"]).removesuffix(" drug product") for m in held]
            names = ["small molecules" if n == "small-molecule" else n for n in names]
            if usual and len(names) > 4:  # a long list says little, so name the ones the fewest countries share
                rare = sorted(range(len(held)), key=lambda i: usual[axis][held[i]])[:3]
                return f"Official records show {words} for {len(names)} modalities. Of these, the fewest countries have such a record for {join([names[i] for i in rare])}.", sorted(sources)
            return f"Official records show {words} for {some(names)}.", sorted(sources)
    if items := covered(cells, "modality"):
        sources = {e["source_id"] for k, x in cells.items() if k.startswith("modality/") for e in x["evidence"]}
        return f"Manufacturing evidence covers {some([low(tax['modalities'][m]['label']) for m in order if m in items])}, with no official commercial record.", sorted(sources)
    if sites := c.get("decrs", {}).get("sites"):
        return f"{plural(sites, 'site')} {'is' if sites == 1 else 'are'} registered with FDA to supply the US, but no record here says what {'it makes' if sites == 1 else 'they make'}.", ["fda_decrs"]
    return "This site holds no manufacturing record for it yet.", []


def changes(c: dict, rules: dict, years: list[int]) -> tuple[str, list[str]]:
    started, home = c.get("trends", {}).get("started") or [], c.get("trends", {}).get("home")
    if not sum(started):
        return "No drug or biologic trial with a site here started in the last ten full years.", ["ctgov"]
    if sum(started[:3]) < rules["min_trials"]:
        return f"Only {plural(sum(started), 'trial')} started here from {years[0]} to {years[-1]}, too few for a trend." if sum(started) < rules["min_trials"] else f"{plural(sum(started), 'trial')} started here from {years[0]} to {years[-1]}, too few at the start for a trend.", ["ctgov"]
    spans, moved = f"between {years[0]} to {years[2]} and {years[-3]} to {years[-1]}", lambda r: f"{'rose' if r > 1 else 'fell'} {abs(r - 1):.0%}" if r < 2 else f"rose to {r:.1f} times as many"  # noqa: E731
    role = ""
    if home and sum(started[-3:]) >= rules["min_trials"]:
        alone = sum(home[-3:]) / sum(started[-3:])
        if alone <= rules["mostly_one_kind"]:
            role = f" It mainly joins international trials: {1 - alone:.0%} of those started since {years[-3]} also run elsewhere."
        elif alone >= 1 - rules["mostly_one_kind"]:
            role = f" Its trials mostly run only here: {'over 99%' if alone > 0.99 else f'{alone:.0%}'} of those started since {years[-3]}."
    parts = [(name, b / a) for name, a, b, said in split(c, rules) if said not in ("too few to compare", "no clear change")]
    compared = [p for p in split(c, rules) if p[3] != "too few to compare"]
    names = {"only here": "trials run only here", "shared": "trials shared with other countries"}
    if len(compared) == 2 and parts:
        one, two = ((names[n], dict(parts).get(n)) for n in ("only here", "shared"))
        say = lambda r: moved(r) if r is not None else "showed no clear change"  # noqa: E731
        text = f"{one[0].capitalize()} {say(one[1])} {spans}, {'and' if (one[1] or 0) > 1 and (two[1] or 0) > 1 else 'while'} {two[0]} {say(two[1])}."
    elif clear(started):
        text = f"Trial starts {moved(trend(started))} {spans}."
    else:
        text = f"Trial starts show no clear change {spans}."
    return text + role, ["ctgov"]


def riser(c: dict, world: dict, tax: dict, rules: dict) -> tuple[str, list[str]] | None:
    """The modality whose trials rose most here, beside the worldwide rise, so a global wave does not read as a national one."""
    found = []
    for m, (a, b) in c.get("trends", {}).get("modality", {}).items():
        if a >= rules["standout_trials"] and b >= rules["min_trials"] and b > a and clear([a, 0, 0, b]) and world.get(m):
            found.append((b / a, m, a, b))
    if not found:
        return None
    ratio, m, a, b = max(found)
    grew = lambda r: f"{times(r)} times as many" if r >= 2 else signed(r)  # noqa: E731
    return f"By modality, trials rose most in {low(tax['modalities'][m]['label'])}, from {a:,} to {b:,} ({grew(ratio)}; worldwide {grew(trend(world[m]))}).", ["ctgov"]


def depends(c: dict, trade: dict | None, tax: dict, rules: dict, names: dict[str, str]) -> tuple[str, list[str]]:
    flows = c.get("trade", {}).get("all")
    if not trade or not flows:
        return "No trade data is held for it.", []
    year = trade["years"][-1]
    bought, sold = (flows.get(way, {}).get("years", {}).get(year, {"value": 0})["value"] for way in ("imports", "exports"))
    if bought < rules["reliance_imports"]:
        return f"Recorded pharma imports in {year} are too small to describe.", ["baci"]
    ratio = sold / bought
    if ratio >= 2:
        text = f"Pharma exports were {times(ratio)} times imports by value in {year}, though exports can include goods made elsewhere."
    elif ratio >= 0.5:
        text = f"Pharma exports came to {ratio:.0%} of imports by value in {year}."
    elif ratio > 0.001:
        text = f"Pharma imports were {times(1 / ratio)} times exports by value in {year}."
    else:
        text = f"It recorded almost no pharma exports in {year} beside its imports."
    size = lambda g: c["trade"][g]["imports"]["years"][year]["value"]  # noqa: E731
    # A group worth a sliver of the total would say little about the country.
    groups = {g: r for g, r in c.get("reliance", {}).items() if g != "all" and r["share"] >= rules["reliance_half"] and size(g) >= rules["reliance_weight"] * bought}
    if groups:
        g = max(groups, key=size)
        r, label = groups[g], tax["trade_groups"][g]["label"]
        seller = the(names.get(r["supplier"], r["supplier"]))
        text += f" {seller[0].upper() + seller[1:]} supplied {r['share']:.0%} of its imports of {low(label)}" + (", though it may pass on goods made elsewhere." if r["passes"] else ".")
    return text, ["baci"]


def trust(answers: dict, tax: dict) -> tuple[str, list[str]]:
    heads = [q for q in tax["profile_headings"] if q != "certainty"]
    at = lambda level: [low(tax["profile_headings"][q]) for q in heads if answers[q].get("support") == level]  # noqa: E731
    well, thin = at("well"), at("thin")
    if well:
        return f"How far to trust this: well supported on {join(well)}{f'; thin on {join(thin)}' if thin else ''}.", []
    return f"How far to trust this: no heading is well supported yet{f', and evidence is thin on {join(thin)}' if thin else ''}.", []


def conclusion(c: dict, answers: dict, trade: dict | None, tax: dict, years: list[int], names: dict[str, str], world: dict | None = None, usual: dict | None = None) -> list[dict]:
    """What the headings add up to, in the same order for every country: what it does, what is changing, what it depends on, how far to trust it.

    Fixed rules write each sentence from figures shown further down. No sentence ranks or scores a country.
    """
    rules = tax["profile_rules"] | {"min_trials": tax["coverage_min_trials"]}
    if not c.get("coverage"):
        return [{"text": "This site holds too little evidence to describe it. That is a gap here, not a finding about the country.", "sources": []}]
    change_text, cited = changes(c, rules, years)
    if rise := riser(c, world or {}, tax, rules):
        change_text += f" {rise[0]}"
    return [{"text": text, "sources": sources} for text, sources in (makes(c, tax, usual), (change_text, cited), depends(c, trade, tax, rules, names), trust(answers, tax))]


def highlights(countries: dict, avg: dict, tax: dict, years: list[int], more: list[dict] = ()) -> list[dict]:
    """The findings on the opening view: one per theme, each picked by a fixed rule that is printed beside it.

    `atlas` marks a finding that also rests on this site's own records, which are dated by the build.
    `more` holds the findings about modalities and supply, from modalities.py.
    """
    out, rules = [], tax["profile_rules"]
    least = rules["highlight_starts"]
    moves = sorted((trend(c["trends"]["started"]), iso3) for iso3, c in countries.items() if "trends" in c and sum(c["trends"]["started"][:3]) >= least)
    if years and moves and moves[0][0] < 1 < moves[-1][0]:
        (fall, down), (rise, up) = moves[0], moves[-1]
        amount, than = change(rise)
        out.append({
            "theme": "Research trend", "sources": ["ctgov"], "atlas": False, "link": f"country={up}&view=compare&with={down}", "see": "Compare the two",
            "turn": {"layer": f"starts/{years[-1]}", "at": [up, down]},
            "text": f"{amount[0].upper() + amount[1:]} trials started in {countries[up]['name']} from {years[-3]} to {years[-1]} {than} from {years[0]} to {years[2]}. In {countries[down]['name']}, {change(fall)[0]} did.",
            "basis": f"The largest rise and fall among the {len(moves)} countries with at least {least} trial starts from {years[0]} to {years[2]}. All countries pooled: {change(avg['trend'])[0]}.",
        })
    # The finding that joins trials with manufacturing leads: holding both is what this site adds.
    out = [h for h in more if h["theme"] == "Testing and making"] + out + [h for h in more if h["theme"] != "Testing and making"]
    listed = sum(bool(c["regulatory"]) for c in countries.values())
    out.append({
        "theme": "Regulators", "sources": ["who_wla", "who_ml"], "atlas": False, "link": "layer=regulatory&view=table", "see": "See the list",
        "turn": {"layer": "regulatory", "at": []},
        "text": f"{listed} of {len(countries)} countries and territories have a regulator on a WHO list of mature authorities.",
        "basis": "WHO-Listed Authorities, or maturity level 3 or 4. Absence is not a finding of weakness.",
    })
    return out
