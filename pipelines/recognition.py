"""Whose inspections of medicine makers (GMP) the EU accepts, for each country's page.

An agreement shows that two authorities rely on each other's inspections. It says nothing about any plant or modality,
and a country outside them is not shown to inspect badly. Nothing here feeds a tier or a band.
"""
from __future__ import annotations

from ema import EEA

EU = set(EEA) - {"ISL", "LIE", "NOR"}


def day(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{int(d)} {'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(m) - 1]} {y}"


def sentence(r: dict) -> str:
    if r["kind"] == "agreement":
        left_out = f" It leaves out {r['excludes']}." if r["excludes"] else ""
        return f"The EU and this country accept each other's GMP inspections, under an agreement in force since {day(r['since'])}. It covers {r['covers']}.{left_out}"
    if r["kind"] == "active_substances":
        return f"On the EU's list of places whose rules for active substances match its own, since {day(r['since'])}. Active substances made here can enter the EU without a written confirmation from the regulator for each plant."
    if r["kind"] == "uk_accepts_eea":
        return "The UK accepts the results of GMP inspections by EEA authorities. The agreement is between the UK and the EU, so EMA's list does not show it."
    raise SystemExit(f"recognition.csv: unknown kind {r['kind']}")


def by_country(table: list[dict], names: dict[str, str], sources: dict[str, dict]) -> dict[str, list[dict]]:
    """Sentences for every country, including those with nothing on record."""
    for r in table:
        if r["iso3"] not in names or sources.get(r["source_id"], {}).get("status") != "live" or not r["record_url"]:
            raise SystemExit(f"recognition.csv: {r['iso3']} {r['kind']} needs a known country, a live source and a link")
    partners = [r for r in table if r["kind"] == "agreement"]
    out = {}
    for iso3 in names:
        found = [{"text": sentence(r), "source_id": r["source_id"], "record_url": r["record_url"]} for r in table if r["iso3"] == iso3]
        if iso3 in EU and partners:
            places = ["the United States" if r["iso3"] == "USA" else names[r["iso3"]] for r in sorted(partners, key=lambda r: names[r["iso3"]])]
            found.append({"text": f"As an EU member, it shares the EU's agreements with {', '.join(places[:-1])} and {places[-1]}. Each side accepts the other's GMP inspections, and each agreement covers different products.",
                          "source_id": partners[0]["source_id"], "record_url": partners[0]["record_url"]})
        out[iso3] = found
    return out
