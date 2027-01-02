"""EU clinical trial register (CTIS): open medicine trials authorised in each EU and EEA country that ClinicalTrials.gov misses.

The same trial is often on both registers, so a trial counts here only when no link to ClinicalTrials.gov turns up:
neither record cites the other's number, and no title there is the same or close. A trial that is on
ClinicalTrials.gov counts only if it is open there but its record leaves this country out.
Where the two registers disagree on whether a trial is open, it does not count.

Only countries whose own regulator authorised the trial count. Sponsors also type in a list of countries outside
Europe. It is not used: it put 94 open trials in North Korea when checked on 1 January 2027.

Only Europe has this register, so its trials can show that a country's research has been seen, but never raise a step.

    python pipelines/ctis.py
"""
from __future__ import annotations

import json
import math
import re
import time
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor

from common import USER_AGENT, country_lookup, get_json, now, save_refreshed
from ctgov import BASE, MEDICINES, STATUSES, places

API = "https://euclinicaltrials.eu/ctis-public-api"
OPEN = [2, 3, 4, 5]  # authorised, recruitment pending, recruiting, and recruitment ended with the trial still running
EEA = ("Austria", "Belgium", "Bulgaria", "Croatia", "Cyprus", "Czechia", "Denmark", "Estonia", "Finland", "France", "Germany", "Greece", "Hungary", "Iceland",
       "Ireland", "Italy", "Latvia", "Liechtenstein", "Lithuania", "Luxembourg", "Malta", "Netherlands", "Norway", "Poland", "Portugal", "Romania", "Slovakia",
       "Slovenia", "Spain", "Sweden")
SINCE = "2021-06-01"  # a trial open in the EU register was moved or added there from 2022, so its other record, if closed, was usually touched then or later
CLOSE = 0.6  # share of a title's distinctive words found in one on ClinicalTrials.gov. In a check, this found nine in ten reworded titles
NUMBER = re.compile(r"20\d\d-5\d{5}-\d\d")
NCT = re.compile(r"NCT0(?!0{7})\d{7}")  # leaves out placeholders such as NCT00000000 and mistyped numbers, which the other register rejects


def search(page: int) -> dict:
    body = {"pagination": {"page": page, "size": 100}, "sort": {"property": "decisionDate", "direction": "DESC"}, "searchCriteria": {"status": OPEN}}
    req = urllib.request.Request(f"{API}/search", json.dumps(body).encode(), {"Content-Type": "application/json", "Accept": "application/json", "User-Agent": USER_AGENT})
    for wait in (5, 20, 0):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except OSError:
            if not wait:
                raise
            time.sleep(wait)
    raise RuntimeError("unreachable")


def eu_trials() -> dict[str, dict]:
    """Every open trial, by number without the resubmission suffix."""
    out, total, page = [], 1, 1
    while len(out) < total:
        got = search(page)
        total = got["pagination"]["totalRecords"]
        if not got["data"]:
            break
        out += got["data"]
        page += 1
    # The search stops at 10,000 results. Publishing part of the list would look like a fall.
    if len({t["ctNumber"] for t in out}) < 0.99 * total:
        raise SystemExit(f"ctis: {len(out)} of {total} trials returned; keeping the previous snapshot")
    return {t["ctNumber"][:14]: t for t in sorted(out, key=lambda t: t["ctNumber"])}


def cited(number: str) -> tuple[str, set[str]]:
    """The ClinicalTrials.gov numbers a trial's full record gives."""
    part = (get_json(f"{API}/retrieve/{number}").get("authorizedApplication") or {}).get("authorizedPartI") or {}
    return number, set(NCT.findall(json.dumps((part.get("trialDetails") or {}).get("clinicalTrialIdentifiers"))))


def other_register(extra: dict[str, str]) -> Iterator[dict]:
    params = {"fields": "NCTId|BriefTitle|OfficialTitle|SecondaryId|OverallStatus|InterventionType|LocationCountry|StartDate", "pageSize": "1000"} | extra
    while True:
        page = get_json(f"{BASE}/studies?{urllib.parse.urlencode(params)}")
        yield from page.get("studies", [])
        if not page.get("nextPageToken"):
            return
        params["pageToken"] = page["nextPageToken"]


def words(title: str) -> set[str]:
    return {w[:7] for w in re.findall(r"[a-z0-9]{3,}", title.lower())}


def squash(title: str) -> str:
    return re.sub(r"[^a-z0-9]", "", title.lower())


class Known:
    """Trials on ClinicalTrials.gov, found by either register's number or by title."""

    def __init__(self, studies: Iterable[dict], lookup: dict[str, str]):
        self.lookup, self.trials = lookup, {}
        self.by_number, self.by_title, self.by_word = defaultdict(set), defaultdict(set), defaultdict(list)
        self.titles: dict[str, list[set[str]]] = {}
        self.add(studies)

    def add(self, studies: Iterable[dict]) -> None:
        for s in studies:
            p = s["protocolSection"]
            i = p["identificationModule"]
            kinds = {x.get("type") for x in p.get("armsInterventionsModule", {}).get("interventions", [])}
            opened = p["statusModule"]["overallStatus"] in STATUSES.split("|")
            # `counted`: where trials.json already counts this trial.
            self.trials[i["nctId"]] = {"open": opened, "counted": places(s, self.lookup)[0] if opened and kinds & MEDICINES else set(),
                                       "start": p["statusModule"].get("startDateStruct", {}).get("date", "")}
            titles = [t for t in (i.get("briefTitle"), i.get("officialTitle")) if t]
            for t in titles:
                if len(squash(t)) > 30:  # a short title can belong to several trials
                    self.by_title[squash(t)].add(i["nctId"])
            self.titles[i["nctId"]] = [words(t) for t in titles]
            for w in words(" ".join(titles)):
                self.by_word[w].append(i["nctId"])
            for x in i.get("secondaryIdInfos", []):
                for n in NUMBER.findall(x.get("id", "")):
                    self.by_number[n].add(i["nctId"])

    def linked(self, number: str, title: str) -> set[str]:
        return self.by_number.get(number, set()) | self.by_title.get(squash(title), set())

    def weight(self, word: str) -> float:
        """How distinctive a word is: rare words count for more."""
        return math.log((len(self.trials) + 1) / (len(self.by_word.get(word, ())) + 1))

    def within(self, title: str, iso3: str) -> bool:
        """Whether a trial already counted in this country has its own title mostly inside this one."""
        mine = words(title)
        return any(sum(map(self.weight, t & mine)) >= CLOSE * sum(map(self.weight, t)) for n, x in self.trials.items() if iso3 in x["counted"] for t in self.titles[n] if t & mine)

    def similar(self, title: str, start: str = "") -> bool:
        """Whether a trial there has most of this title's distinctive words. Errs towards yes, so the count errs low.

        With a start date, the two must also start within a year of each other. Titles such as "a single ascending dose study in
        healthy volunteers" fit many trials. On 80 trials with a known match, the date cut those caught from 75 to 68.
        """
        weight = {w: self.weight(w) for w in words(title)}
        score: Counter = Counter()
        for w, x in weight.items():
            for n in self.by_word.get(w, ()):
                score[n] += x
        enough = CLOSE * sum(weight.values())
        return any(x >= enough and near(start, self.trials[n]["start"]) for n, x in score.items())


def near(a: str, b: str) -> bool:
    """Whether two dates, written year first, are within 12 months. Yes if either is missing."""
    months = [int(d[:4]) * 12 + int(d[5:7] or 1) for d in (a, b) if d]
    return len(months) < 2 or abs(months[0] - months[1]) <= 12


def authorised(trial: dict, lookup: dict[str, str]) -> set[str]:
    """Countries where the trial is open now. The register writes them as `Iceland:4`, the number being its status there."""
    pairs = (c.rpartition(":") for c in trial["trialCountries"])
    return {lookup[name.lower()] for name, _, status in pairs if status in map(str, OPEN) and name.lower() in lookup}


def tally(trials: dict[str, dict], links: dict[str, set[str]], alike: set[str], known: Known, lookup: dict[str, str]) -> dict[str, dict]:
    """Per country: open trials in the EU register, and how many of them ClinicalTrials.gov misses."""
    out: dict[str, dict] = {}
    for number, t in trials.items():
        found = [known.trials[n] for n in links.get(number, ()) if n in known.trials]
        missed = bool(found) and all(x["open"] for x in found) if links.get(number) else number not in alike
        here = authorised(t, lookup)
        counted = set().union(*(x["counted"] for x in found))
        for iso3 in authorised(t, lookup):
            c = out.setdefault(iso3, {"open": 0, "extra": 0})
            c["open"] += 1
            # Sponsors sometimes cite a parent study, while the trial itself is there under another number.
            c["extra"] += missed and iso3 not in counted and not (found and known.within(t["ctTitle"], iso3))
    return out


def main() -> None:
    lookup, started = country_lookup(), now()
    trials = eu_trials()
    where = " OR ".join(f'"{c}"' for c in EEA)
    still = " OR ".join(f"AREA[OverallStatus]{s}" for s in STATUSES.split("|"))  # some open records have not been touched for years
    known = Known(other_register({"filter.advanced": f"AREA[StudyType]INTERVENTIONAL AND (AREA[LastUpdatePostDate]RANGE[{SINCE},MAX] OR {still}) AND (AREA[LocationCountry]({where}) OR AREA[LocationCountry]MISSING)"}), lookup)
    links = {n: known.linked(n, t["ctTitle"]) for n, t in trials.items()}
    # Only trials still unmatched need their full record opened, one request each.
    alike = {n for n, t in trials.items() if not links[n] and known.similar(t["ctTitle"])}
    unsure = [t["ctNumber"] for n, t in trials.items() if not links[n] and n not in alike]
    with ThreadPoolExecutor(4) as pool:
        for number, ncts in pool.map(cited, unsure):
            links[number[:14]] |= ncts
    missing = sorted(set().union(*links.values()) - known.trials.keys())
    for i in range(0, len(missing), 100):
        known.add(other_register({"filter.ids": ",".join(missing[i:i + 100])}))
    print(f"ctis: {len(trials)} open trials, {len(unsure)} records opened")
    save_refreshed("ctis.json", {"source_id": "ctis", "data_as_of": started[:10], "retrieved_at": started, "countries": tally(trials, links, alike, known, lookup)},
                   size=lambda cs: sum(c["open"] for c in cs.values()))


if __name__ == "__main__":
    main()
