"""One modality at a time, worldwide: what is moving, where it is tested, where it is made, and who supplies it.

Fixed rules write every sentence, as in the country profile. Trials are never read as manufacturing, and trade is
shown without a map, a value or an order of countries: sentences, and each importer grouped under its largest supplier, A to Z.
"""
from __future__ import annotations

from collections import Counter

from insight import change, clear, join, low, pct, plural, signed, stages, the, trend

# The customs group that holds each modality, and what else it holds. Modalities without a code of their own have none.
TRADE = {
    "vaccine": ("vaccine", "The customs code covers conventional and mRNA vaccines together."),
    "mrna": ("vaccine", "The customs code covers conventional and mRNA vaccines together."),
    "mab_mamm": ("immuno", "The customs codes cover antibodies, antibody-drug conjugates, interferons and growth factors together."),
    "adc": ("immuno", "The customs codes cover antibodies, antibody-drug conjugates, interferons and growth factors together."),
    "plasma": ("blood", "The customs code covers plasma-derived medicines, raw plasma and animal serum together."),
    "sm_dp": ("packed", "The customs code covers packaged medicines apart from vaccines, blood and immunological products, so some are not small molecules."),
    "sm_api": ("antibiotic", "Antibiotics are the only drug substance with a clear customs code, so this says nothing about other APIs."),
}


def moving(m: str, trends: dict, years: list[int]) -> list[tuple[str, list[str]]]:
    world = (trends or {}).get("world", {})
    started = world.get(m)
    if not started or not years:
        return []
    a, b = sum(started[:3]), sum(started[-3:])
    spans = f"from {a:,} in {years[0]} to {years[2]} to {b:,} in {years[-3]} to {years[-1]}"
    if not clear(started):
        return [(f"Trial starts went {spans}. Chance alone could explain that difference.", ["ctgov"])]
    amount, than = change(b / a)
    return [(f"Trial starts went {spans}: {amount}. All drug and biologic trials together: {signed(trend(world['all']))}.", ["ctgov"])]


def tested(m: str, trends: dict, years: list[int], countries: dict, rules: dict) -> list[tuple[str, list[str]]]:
    world = (trends or {}).get("world", {})
    if not world.get(m) or sum(world[m][-3:]) < rules["min_trials"]:
        return []
    first, last = sum(world[m][:3]), sum(world[m][-3:])
    pairs = {k: c["modality"][m] for k, c in trends["countries"].items() if m in c.get("modality", {}) and k in countries}
    top = sorted(pairs, key=lambda k: (-pairs[k][1], k))[:3]
    say = lambda k: f"{the(countries[k]['name'])} ({pct(pairs[k][1] / last)}{f', from {pct(pairs[k][0] / first)}' if first >= rules['min_trials'] else ''})"  # noqa: E731
    since = f" The earlier figure is for {years[0]} to {years[2]}." if first >= rules["min_trials"] else ""
    home = sum(world[f"home/{m}"][-3:]) / last
    return [(f"Of the trials started from {years[-3]} to {years[-1]}, the most had a site in {join([say(k) for k in top])}.{since} A trial can have sites in several countries.", ["ctgov"]),
            (f"{pct(home)} of these trials have sites in one country only.", ["ctgov"])]


MAKING = ("clinical_ds", "commercial_ds", "clinical_dp", "commercial_dp")


def made(m: str, tax: dict, countries: dict) -> tuple[list[tuple[str, list[str]]], dict]:
    def held(axes: tuple, tier: str | None = None) -> dict[str, set]:
        out = {}
        for k, c in countries.items():
            cells = [x for a in axes if (x := c.get("cells", {}).get(f"modality/{m}/{a}")) and x["evidence"] and (tier is None or x["tier"] == tier)]
            if cells:
                out[k] = {e["source_id"] for x in cells for e in x["evidence"]}
        return out
    ds, dp, firm = held(("clinical_ds", "commercial_ds")), held(("clinical_dp", "commercial_dp")), held(("commercial_ds",), "T1")
    sources = lambda *found: sorted(set().union(*(s for f in found for s in f.values()), set()))  # noqa: E731
    place = lambda n: "1 country" if n == 1 else f"{n} countries"  # noqa: E731
    lines = []
    one_kind = len({a[-2:] for a in stages(tax, m)}) == 1  # such as an active ingredient: the label already says which stage
    if one_kind:
        either = ds | dp
        lines.append((f"{place(len(either))[0].upper() + place(len(either))[1:]} {'has' if len(either) == 1 else 'have'} a manufacturing record here.", sources(ds, dp)))
    elif ds or dp:
        both = len(set(ds) & set(dp))
        text = f"Drug substance has a record in {place(len(ds)) if ds else 'no country'} and drug product in {place(len(dp)) if dp else 'no country'}; {both or 'none'} {'has' if both == 1 else 'have'} both."
        lines.append((text, sources(ds, dp)))
    else:
        lines.append(("No manufacturing record is held for this modality yet. That is a gap in this site.", []))
    if firm and not one_kind:
        names = [the(x) for x in sorted(countries[k]["name"] for k in firm)]
        lines.append((f"Official records show commercial drug substance in {place(len(firm))}{f': {join(names)}' if len(names) <= 12 else ''}.", sources(firm)))
    elif (ds or dp) and not one_kind:
        lines.append(("No country has an official record of commercial drug substance here yet.", sources(ds)))
    return lines, {"ds": len(ds), "dp": len(dp)}


def companies(m: str, countries: dict) -> tuple[list[tuple[str, list[str]]], int]:
    where: dict[str, set] = {}
    sources = set()
    for k, c in countries.items():
        for x in c.get("companies", []):
            if found := [y for y in x["makes"] if y["item"] == m]:
                where.setdefault(x["name"], set()).add(k)
                sources |= {y["source_id"] for y in found}
    if not where:
        return [("No company is named as a maker yet.", [])], 0
    places = len(set().union(*where.values()))
    wide = sum(len(v) > 1 for v in where.values())
    named = f"{len(where):,} compan{'y is' if len(where) == 1 else 'ies are'} named as maker{'' if len(where) == 1 else 's'}, in {places} countr{'y' if places == 1 else 'ies'}."
    return [(f"{named}{f' {wide} of them {'is' if wide == 1 else 'are'} named in more than one country.' if wide else ''} More names can mean better sources, not more makers.", sorted(sources))], len(where)


def supplied(m: str, trade: dict | None, tax: dict, countries: dict) -> list[tuple[str, list[str]]]:
    if not trade or m not in TRADE:
        return []
    group, note = TRADE[m]
    rows = [c["reliance"][group] for c in countries.values() if group in c.get("reliance", {})]
    if not rows:
        return []
    names = trade.get("other_places", {})
    (lead, n), = Counter(r["supplier"] for r in rows).most_common(1)
    half = sum(r["share"] >= tax["profile_rules"]["reliance_half"] for r in rows)
    name = the(countries[lead]["name"] if lead in countries else names.get(lead, lead))
    hub = f" {name[0].upper() + name[1:]} may pass on goods made elsewhere." if any(r["passes"] for r in rows if r["supplier"] == lead) else ""
    return [(f"{tax['trade_groups'][group]['label']}: {name} is the largest supplier to {n} of {len(rows)} importing countries in {trade['years'][-1]}. In {half} of the {len(rows)}, one supplier provides at least half of imports.{hub} {note}", ["baci"])]


def concentrated(m: str, products: list[dict], countries: dict) -> list[tuple[str, list[str]]]:
    """How many EU-authorised products rest on one country for their active substance. From EMA documents, so biologics only."""
    mine = [p for p in products if m in p["items"]]
    if not mine:
        return []
    alone = [p for p in mine if len(set(p["countries"])) == 1]
    those = "all" if len(alone) == len(mine) else f"{len(alone) or 'none'}"
    lines = [f"EMA documents name who makes the active substance of {plural(len(mine), 'EU-authorised product')} of this type. For {those} of them{f' ({pct(len(alone) / len(mine))})' if alone and len(mine) >= 20 else ''}, every maker named is in one country."]
    if len(alone) >= 20:
        (most, n), = Counter(p["countries"][0] for p in alone).most_common(1)
        lines[0] += f" That country is most often {the(countries[most]['name'])} ({n})."
    shared: dict[str, set] = {}
    for p in mine:
        shared.setdefault(p["medicine"], set()).update(p["countries"])
    if len(shared) < len(mine):
        one = sum(len(v) == 1 for v in shared.values())
        lines.append(f"Counting products with the same active substance together, {one or 'none'} of {len(shared)} medicines {'rests' if one == 1 else 'rest'} on one country.")
    if copies := [p for p in mine if p["biosimilar"]]:
        places = sorted(countries[k]["name"] for k in {k for p in copies for k in p["countries"]})
        lines.append(f"{len(copies)} of the products {'is a biosimilar' if len(copies) == 1 else 'are biosimilars'}, with the active substance made in {the(places[0]) if len(places) == 1 else f'{len(places)} countries'}{f': {join([the(x) for x in places])}' if 1 < len(places) <= 12 else ''}.")
    lines.append("This covers products authorised for the whole EU. The same medicine can have other makers for other markets.")
    return [(x, ["ema_sites", "ema_medicines"]) for x in lines]


HEADINGS = {"moving": "Is it growing?", "tested": "Where is it tested?", "made": "Where is it made?", "concentrated": "How concentrated is it?", "companies": "Who makes it?", "supplied": "Who supplies it?"}


def analyse(countries: dict, trends: dict | None, trade: dict | None, tax: dict, products: list[dict] = ()) -> dict:
    """For each modality: the answers, and the figures for the side-by-side table. Nothing here orders countries."""
    rules = tax["profile_rules"] | {"min_trials": tax["coverage_min_trials"]}
    years, out = (trends or {}).get("years", []), {}
    for m in tax["modalities"]:
        made_lines, counts = made(m, tax, countries)
        firm_lines, firms = companies(m, countries)
        answers = {"moving": moving(m, trends, years), "tested": tested(m, trends, years, countries, rules), "made": made_lines, "concentrated": concentrated(m, products, countries), "companies": firm_lines, "supplied": supplied(m, trade, tax, countries)}
        started = (trends or {}).get("world", {}).get(m)
        out[m] = {"answers": {q: [{"text": t, "sources": s} for t, s in lines] for q, lines in answers.items() if lines}, "companies": firms} | counts
        if started:
            out[m] |= {"started": started, "clear": clear(started)}
        if m in TRADE and answers["supplied"]:
            out[m]["group"] = TRADE[m][0]
    used = {x["group"] for x in out.values() if "group" in x}
    return {"suppliers": {g: {k: c["reliance"][g]["supplier"] for k, c in countries.items() if g in c.get("reliance", {})} for g in sorted(used)},
            "headings": HEADINGS, "years": years, "all": (trends or {}).get("world", {}).get("all", []), "items": out}


def findings(trends: dict | None, trade: dict | None, countries: dict, tax: dict) -> list[dict]:
    """Findings about the world for the opening view, each picked by the fixed rule printed in its basis.

    `turn` names the map a finding describes and the countries to face, so the opening view can show it on the globe.
    """
    rules, out = tax["profile_rules"], []
    gaps = []
    for m, x in tax["modalities"].items():
        if x.get("match"):  # its trials are tagged
            tested = {k for k, c in countries.items() if c.get("activity", {}).get(f"modality/{m}", {}).get("trials", 0) >= rules["standout_trials"]}
            on_record = {k for k, c in countries.items() if any(c.get("cells", {}).get(f"modality/{m}/{a}", {}).get("evidence") for a in MAKING)}
            gaps.append((len(tested) - len(on_record), m, len(tested), len(on_record)))
    if gaps and max(gaps)[0] > 0:
        _, m, tested, on_record = max(gaps)
        out.append({
            "theme": "Testing and making", "sources": ["ctgov"], "atlas": True, "link": "view=charts", "see": "See every modality",
            "turn": {"layer": f"both/{m}", "at": []},
            "text": f"{tested} countries have at least {rules['standout_trials']} open trials of {low(tax['modalities'][m]['label'])}. Records show making in {on_record or 'none'}.",
            "basis": f"The widest gap between the two counts, among the {len(gaps)} modalities whose trials are tagged. Making means any record of drug substance or drug product, including for trials. Trials never count as evidence of making, and a missing record can be a gap in this site.",
        })
    world, years = (trends or {}).get("world", {}), (trends or {}).get("years", [])
    least = rules["highlight_modality_starts"]
    rising = {m: trend(world[m]) for m in tax["modalities"] if years and sum(world.get(m, [])[:3]) >= least and clear(world[m]) and trend(world[m]) > 1}
    if rising:
        m = max(rising, key=lambda k: (rising[k], k))
        first, last = sum(world[m][:3]), sum(world[m][-3:])
        pairs = {k: c["modality"][m] for k, c in trends["countries"].items() if m in c.get("modality", {}) and k in countries}
        top = max(pairs, key=lambda k: (pairs[k][1], k))
        amount, than = change(rising[m])
        place = the(countries[top]["name"])
        out.append({
            "theme": "Modalities", "sources": ["ctgov"], "atlas": False, "link": f"view=modality&modality={m}", "see": "See the analysis",
            "turn": {"layer": f"research/modality/{m}", "at": [top]},
            "text": f"{amount[0].upper() + amount[1:]} trials of {low(tax['modalities'][m]['label'])} started from {years[-3]} to {years[-1]} {than} from {years[0]} to {years[2]}. {place[0].upper() + place[1:]} had a site in {pct(pairs[top][1] / last)} of them, against {pct(pairs[top][0] / first)} before.",
            "basis": f"The largest rise among modalities with at least {least} trial starts from {years[0]} to {years[2]}, and the country with a site in most of the recent trials. Trials are matched by keyword. All drug and biologic trials: {signed(trend(world['all']))}.",
        })
    lead = []
    for g, x in tax["trade_groups"].items():
        rows = [c["reliance"][g] for c in countries.values() if g in c.get("reliance", {})]
        if g != "all" and len(rows) >= rules["highlight_importers"]:
            (seller, n), = Counter(r["supplier"] for r in rows).most_common(1)
            lead.append((n / len(rows), g, seller, n, len(rows), x["label"]))
    if trade and lead:
        _, g, seller, n, of, label = max(lead)
        name = the(countries[seller]["name"] if seller in countries else trade.get("other_places", {}).get(seller, seller))
        out.append({
            "theme": "Supply", "sources": ["baci"], "atlas": False, "link": f"country={seller}&layer=trade/{g}/exports" if seller in countries else f"layer=trade/{g}/imports", "see": "Draw its exports on the globe" if seller in countries else "Choose a country to see its suppliers",
            "text": f"{name[0].upper() + name[1:]} is the largest supplier of {low(label)} to {n} of the {of} countries that import them in quantity.",
            "basis": f"The product group where one country is most often the largest supplier, among groups that at least {rules['highlight_importers']} countries import. Counts countries with at least $1 million of imports in {trade['years'][-1]}. Trade shows goods crossing a border, not where they were made.",
        })
    return out
