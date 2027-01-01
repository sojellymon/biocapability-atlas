"""Published reasons for large changes in trial starts: a short curated list, each with its source and its limits.

A reason is shown only while the data still shows the change it explains, so an old one drops out by itself.
"""
from __future__ import annotations

import re
from collections import defaultdict

TRIALS = ("all", "only here", "shared")
DIRECTIONS = ("rise", "fall")


def by_country(table: list[dict[str, str]], known: set[str], sources: dict[str, dict]) -> dict[str, list[dict]]:
    out, errors = defaultdict(list), []
    for r in table:
        checks = {
            "unknown country": r["iso3"] in known,
            f"trials must be one of {', '.join(TRIALS)}": r["trials"] in TRIALS,
            "direction must be rise or fall": r["direction"] in DIRECTIONS,
            "source not live": sources.get(r["source_id"], {}).get("status") == "live",
            "record_url must be an https link": r["record_url"].startswith("https://"),
            "record_date must be YYYY-MM-DD": bool(re.fullmatch(r"\d{4}-\d\d-\d\d", r["record_date"])),
            "no summary": bool(r["summary"]),
        }
        errors += [f"{getattr(r, 'where', 'reasons')}: {problem}" for problem, ok in checks.items() if not ok]
        out[r["iso3"]].append({k: r[k] for k in ("trials", "direction", "source_id", "record_url", "record_date", "summary")})
    if errors:
        raise SystemExit("\n".join(errors))
    return dict(out)
