"""Check a search run before it is merged: python pipelines/check_run.py 2027-01-04 [base, default origin/main]

Run it on the run's branch after `python pipelines/bands.py`, with everything committed. It stops a run that
touched anything but its own new files, left a target unexplained, or added more than it may.
Exit code 0: may be merged once the tests pass. 1: fix it. 2: sound, but the owner decides.
"""
from __future__ import annotations

import csv
import io
import json
import re
import subprocess
import sys
from collections import Counter
from urllib.parse import urlparse

from common import ROOT, rows

OUTCOMES = {
    "entry": {"added", "nothing", "rejected", "unclear"},
    "source": {"adopt", "rejected", "retry", "needs owner"},
    "discover": {"added", "nothing"},
}
EXPLAIN = {"rejected", "unclear", "adopt", "retry", "needs owner"}  # outcomes that must say why
MOST_ROWS, MOST_SOURCES, MOST_MOVES = 30, 5, 3
# The owner agreed on 2027-01-01 to single facts from pages that state no reuse terms. Only these two notes count as that.
NO_TERMS = {"No reuse terms found. Single facts in our own words with a link",
            "Copyright notice only; no reuse terms found. Single facts in our own words with a link"}
MOST_FACTS = 5  # from one such source in a run; more looks like copying a register
TABLES = ("evidence", "searched", "sources", "changes", "search_runs")
LEADS, BANDS = "data/curated/source_leads.csv", "data/refreshed/bands.json"


def table(text: str | None) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text))) if text else []


def entry(r: dict) -> str:
    return f"{r['iso3']} {r['dimension']}/{r['item']}/{r['axis']}"


def files_allowed(changed: list[tuple[str, str]], run: str) -> list[str]:
    """Errors for anything changed that a run may not change. `changed` is (git status letter, path)."""
    new = re.compile(rf"data/curated/({'|'.join(TABLES)})/{run}(-search)?\.csv")
    return [f"{path}: a search run may only add its own {run} files and update the source leads and the band log"
            for status, path in changed if not (status == "M" and path in (LEADS, BANDS)) and not (status == "A" and new.fullmatch(path))]


def check(run: str, log: list[dict], evidence: list[dict], searched: list[dict], sources: list[dict], old_urls: set[tuple[str, str]]) -> list[str]:
    errors = []
    if not log:
        return [f"no log for {run}"]
    for r in log:
        where = f"log, {r['target']}"
        if r["run"] != run:
            errors.append(f"{where}: dated {r['run']}, not {run}")
        if r["outcome"] not in OUTCOMES.get(r["kind"], set()):
            errors.append(f"{where}: outcome {r['outcome']!r} is not one of {sorted(OUTCOMES.get(r['kind'], set()))}")
        if r["outcome"] in EXPLAIN and not r["note"].strip():
            errors.append(f"{where}: say why in the note")
    for target, n in Counter(r["target"] for r in log).items():
        if n > 1:
            errors.append(f"log, {target}: listed {n} times")
    by = {o: {r["target"] for r in log if r["kind"] == "entry" and r["outcome"] == o} for o in OUTCOMES["entry"]}
    found, empty = {entry(r) for r in evidence}, {entry(r) for r in searched}
    for target in sorted(by["added"] ^ found):
        errors.append(f"{target}: 'added' in the log and a row in the evidence file must go together")
    for target in sorted(by["nothing"] ^ empty):
        errors.append(f"{target}: 'nothing' in the log and a row in the searched file must go together")
    for r in evidence:
        where = f"evidence, {entry(r)}"
        if r["reviewed_on"]:
            errors.append(f"{where}: only the owner fills in reviewed_on")
        if not r["record_date"] or r["record_date"] > run:
            errors.append(f"{where}: needs a record date no later than the run")
        if urlparse(r["record_url"]).path in ("", "/"):
            errors.append(f"{where}: links to a home page, not a record")
        if (entry(r), r["record_url"]) in old_urls:
            errors.append(f"{where}: this record is already on the atlas")
    for r in searched:
        if r["searched_on"] != run or not r["sources_checked"].strip():
            errors.append(f"searched, {entry(r)}: needs the run's date and the sources checked")
    used = {r["source_id"] for r in evidence}
    for r in sources:
        if r["source_id"] not in used:
            errors.append(f"source {r['source_id']}: no record uses it")
        if r["status"] != "live" or not r["terms_note"].strip():
            errors.append(f"source {r['source_id']}: needs status live and a note on its terms")
        if r["terms_checked"]:
            errors.append(f"source {r['source_id']}: only the owner fills in terms_checked")
    if len(evidence) > MOST_ROWS:
        errors.append(f"{len(evidence)} evidence rows; a run may add {MOST_ROWS}")
    if len(sources) > MOST_SOURCES:
        errors.append(f"{len(sources)} new sources; a run may add {MOST_SOURCES}")
    return errors


def no_terms(evidence: list[dict], sources: list[dict]) -> Counter:
    """Records in this run from each source that states no reuse terms, old or new."""
    silent = {r["source_id"] for r in sources if r["terms_note"].strip().rstrip(".") in NO_TERMS}
    return Counter(r["source_id"] for r in evidence if r["source_id"] in silent)


def for_owner(before: dict[str, dict], after: dict[str, dict], sources: list[dict], silent: Counter) -> list[str]:
    """Reasons to leave the merge to the owner. `sources` are the new ones, `silent` the result of no_terms()."""
    moved = [(k, before[k]["band"], after[k]["band"]) for k in sorted(after) if k in before and before[k]["band"] != after[k]["band"]]
    out = []
    if len(moved) > MOST_MOVES:
        out.append(f"{len(moved)} countries change band: {', '.join(k for k, _, _ in moved)}")
    out += [f"{k} moves more than one band" for k, a, b in moved if a is not None and b is not None and abs(a - b) > 1]
    out += [f"{n} records from {k}, which states no reuse terms; a run may use {MOST_FACTS}" for k, n in silent.items() if n > MOST_FACTS]
    unclear = r"unclear|not clear|no (reuse )?terms|no licen[cs]e|rights reserved|permission|prohibit|restrict|not allowed"
    return out + [f"source {r['source_id']} has unclear or restrictive terms" for r in sources
                  if r["source_id"] not in silent and re.search(unclear, r["terms_note"], re.I)]


def main() -> None:
    run, base = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "origin/main"

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout

    def mine(name: str) -> list[dict]:
        folder = ROOT / "data" / "curated" / name
        return [r for f in (f"{run}.csv", f"{run}-search.csv") if (folder / f).exists() for r in table((folder / f).read_text(encoding="utf-8"))]

    if git("status", "--porcelain"):
        raise SystemExit("Commit everything first.")
    start = git("merge-base", base, "HEAD").strip()
    changed = [tuple(line.split("\t", 1)) for line in git("diff", "--name-status", "--no-renames", start, "HEAD").splitlines()]
    old = [f for f in git("ls-tree", "-r", "--name-only", start, "data/curated").splitlines() if re.match(r"data/curated/evidence(\.csv|/)", f)]
    old_urls = {(entry(r), r["record_url"]) for f in old for r in table(git("show", f"{start}:{f}"))}
    evidence, sources = mine("evidence"), mine("sources")
    errors = files_allowed(changed, run) + check(run, mine("search_runs"), evidence, mine("searched"), sources, old_urls)
    if errors:
        raise SystemExit("\n".join(errors))
    before = json.loads(git("show", f"{start}:{BANDS}"))["countries"]
    everything = {r["source_id"]: r for r in rows("sources.csv")}
    silent = no_terms(evidence, list(everything.values()))
    reasons = for_owner(before, json.loads((ROOT / BANDS).read_text(encoding="utf-8"))["countries"], sources, silent)
    print(f"{run}: {len(evidence)} records, {len(mine('searched'))} fruitless searches, {len(sources)} new sources. Checks passed.")
    if silent:
        print("List in the pull request and the report. These state no reuse terms:\n" + "\n".join(
            f"- {everything[k]['name']}, {everything[k]['url']} ({n} record{'s' * (n > 1)})" for k, n in sorted(silent.items())))
    if reasons:
        print("The owner decides this one:\n" + "\n".join(f"- {r}" for r in reasons))
        raise SystemExit(2)


if __name__ == "__main__":
    main()
