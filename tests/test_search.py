import sys
import unittest
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import check_run  # noqa: E402
import download  # noqa: E402
import next_searches  # noqa: E402
from common import rows, taxonomy  # noqa: E402

RUN = "2027-01-04"
TODAY = date.fromisoformat(RUN)


def log(target="EGY modality/adc/commercial_dp", outcome="added", kind="entry", note=""):
    return {"run": RUN, "kind": kind, "target": target, "why": "", "outcome": outcome, "note": note}


def record(**over):
    return {"iso3": "EGY", "dimension": "modality", "item": "adc", "axis": "commercial_dp", "source_id": "s", "record_url": "https://a.org/x",
            "record_date": "2026-06-01", "reviewed_on": ""} | over


class Picks(unittest.TestCase):
    def pick(self, countries, priorities=(), searched=(), history=(), leads=(), elsewhere=()):
        people = {k: 5_000_000 for k in countries} | {"TUV": 10_000}
        return next_searches.picks(countries, people, taxonomy(), list(priorities), list(searched), list(history), list(leads), TODAY, list(elsewhere))

    def test_ranked_gaps_come_first_and_rest_after_a_search(self):
        ranked = [{"rank": "1", "iso3": "KEN", "entry": "modality/plasma/commercial_dp", "reason": "no record"}]
        first = self.pick({"KEN": {"region": "a"}}, ranked)[0]
        self.assertEqual(first["target"], "KEN modality/plasma/commercial_dp")
        searched = {"iso3": "KEN", "dimension": "modality", "item": "plasma", "axis": "commercial_dp"}
        for gone in ({"searched": [searched | {"searched_on": "2026-12-01"}]}, {"history": [log("KEN modality/plasma/commercial_dp", "unclear") | {"run": "2026-12-28"}]}):
            self.assertNotIn(first["target"], [p["target"] for p in self.pick({"KEN": {"region": "a"}}, ranked, **gone)])
        again = self.pick({"KEN": {"region": "a"}}, ranked, searched=[searched | {"searched_on": "2026-01-01"}])
        self.assertEqual(again[0]["target"], first["target"])

    def test_spread_and_size(self):
        got = self.pick({k: {"region": k[0]} for k in ("AAA", "ABB", "BAA", "BBB", "CAA", "CBB", "DAA", "TUV")})
        entries = [p for p in got if p["kind"] == "entry"]
        self.assertLessEqual(len(entries), sum(next_searches.PICKS.values()))
        self.assertLessEqual(max(sum(p["target"].startswith(k) for p in entries) for k in ("AAA", "BAA")), next_searches.PER_COUNTRY)
        self.assertFalse([p for p in entries if p["target"].startswith("TUV")], "small places wait until ranked")
        self.assertEqual(len(entries), len({p["target"] for p in entries}))

    def test_countries_searched_elsewhere_are_left_until_the_date(self):
        both, mine = {"KEN": {"region": "a"}, "EGY": {"region": "b"}}, {"iso3": "KEN", "dimension": "modality"}
        made = lambda **kw: [p["target"] for p in self.pick(both, **kw) if p["target"].startswith("KEN modality")]  # noqa: E731
        self.assertTrue(made(elsewhere=[mine | {"until": "2027-01-03"}]), "the date has passed")
        away = [mine | {"until": RUN}]
        self.assertEqual(made(elsewhere=away), [])
        ranked = {"rank": "1", "iso3": "KEN", "entry": "modality/plasma/commercial_dp", "reason": "no record"}
        self.assertEqual(made(elsewhere=away, priorities=[ranked]), ["KEN modality/plasma/commercial_dp"])

    def test_ageing(self):
        shelf = {"proxy": 24}
        cell = lambda *d: {"evidence": [{"record_date": x, "evidence_class": "proxy"} for x in d]}  # noqa: E731
        self.assertTrue(next_searches.ageing(cell("2025-01-20"), TODAY, shelf))
        self.assertFalse(next_searches.ageing(cell("2025-01-20", "2026-06-01"), TODAY, shelf), "one newer record is enough")

    def test_one_open_lead_oldest_first(self):
        leads = [{"lead": n, "status": s, "last_checked": d, "would_fill": ""} for n, s, d in
                 (("a", "rejected", "2026-01-01"), ("b", "retry", "2026-12-01"), ("c", "untested", "2026-11-01"))]
        self.assertEqual([p["target"] for p in self.pick({}, leads=leads) if p["kind"] == "source"], ["c"])


class Gate(unittest.TestCase):
    def check(self, log_=None, evidence=None, searched=(), sources=(), old=()):
        return check_run.check(RUN, [log()] if log_ is None else log_, [record()] if evidence is None else evidence, list(searched), list(sources), set(old))

    def test_a_sound_run_passes(self):
        self.assertEqual(self.check(), [])
        empty = {"iso3": "EGY", "dimension": "modality", "item": "adc", "axis": "commercial_dp", "searched_on": RUN, "sources_checked": "x"}
        self.assertEqual(self.check([log(outcome="nothing")], [], [empty]), [])

    def test_what_is_refused(self):
        new = {"source_id": "s", "status": "live", "terms_note": "CC BY", "terms_checked": ""}
        for why, got in {
            "no outcome": self.check([log(outcome="")], []),
            "no reason": self.check([log(outcome="unclear")], []),
            "unlogged record": self.check([log(outcome="unclear", note="x")]),
            "logged, no record": self.check(evidence=[]),
            "unlogged fruitless": self.check([log(outcome="nothing")], []),
            "reviewed": self.check(evidence=[record(reviewed_on=RUN)]),
            "undated": self.check(evidence=[record(record_date="")]),
            "future": self.check(evidence=[record(record_date="2027-02-01")]),
            "home page": self.check(evidence=[record(record_url="https://a.org/")]),
            "duplicate": self.check(old=[("EGY modality/adc/commercial_dp", "https://a.org/x")]),
            "unused source": self.check(sources=[new | {"source_id": "t"}]),
            "terms missing": self.check(sources=[new | {"terms_note": ""}]),
            "too many": self.check(evidence=[record(record_url=f"https://a.org/{i}") for i in range(check_run.MOST_ROWS + 1)]),
        }.items():
            self.assertTrue(got, why)
        self.assertEqual(self.check(sources=[new]), [])

    def test_only_its_own_new_files(self):
        fine = [("A", f"data/curated/evidence/{RUN}-search.csv"), ("A", f"data/curated/search_runs/{RUN}.csv"), ("M", check_run.LEADS), ("A", f"{check_run.MOVES}/{RUN}-search.json")]
        self.assertEqual(check_run.files_allowed(fine, RUN), [])
        for bad in (("M", "pipelines/build.py"), ("M", "data/curated/evidence.csv"), ("M", f"data/curated/evidence/{RUN}-search.csv"), ("D", check_run.LEADS),
                    ("A", "data/curated/evidence/other.csv"), ("M", "data/curated/taxonomy.json"), ("M", "data/refreshed/bands.json"), ("A", f"{check_run.MOVES}/other.json")):
            self.assertTrue(check_run.files_allowed([bad], RUN), bad)

    def test_what_goes_to_the_owner(self):
        moved = lambda *to: [{"iso3": k, "from": 1, "to": v} for k, v in zip("ABCDEF", to)]  # noqa: E731
        self.assertEqual(check_run.for_owner(moved(2), [{"source_id": "s", "terms_note": "CC BY 4.0"}], Counter()), [])
        self.assertTrue(check_run.for_owner(moved(3), [], Counter()))
        self.assertTrue(check_run.for_owner(moved(2, 2, 2, 2), [], Counter()))
        for note in ("Terms unclear", "All rights reserved; no reuse terms found. Single facts in our own words with a link", "Written permission needed",
                     "No reuse terms found. The whole register"):
            source = [{"source_id": "s", "terms_note": note}]
            self.assertTrue(check_run.for_owner([], source, check_run.no_terms([record()], source)), note)

    def test_single_facts_from_pages_that_state_no_terms(self):
        for note in check_run.NO_TERMS:
            source = [{"source_id": "s", "terms_note": note}]
            silent = check_run.no_terms([record()] * check_run.MOST_FACTS, source)
            self.assertEqual(silent, {"s": check_run.MOST_FACTS})
            self.assertEqual(check_run.for_owner([], source, silent), [])
            self.assertEqual(download.held_back({"s": note}) - download.HELD_BACK, {"s"}, "kept out of the download")
            many = check_run.no_terms([record()] * (check_run.MOST_FACTS + 1), source)
            self.assertTrue(check_run.for_owner([], [], many), "a source already on the atlas counts too")


class Files(unittest.TestCase):
    """The lists in the repository hold together, whoever edits them."""

    def test_logs_are_finished(self):
        for r in rows("search_runs.csv"):
            self.assertIn(r["outcome"], check_run.OUTCOMES[r["kind"]], r)

    def test_leads_and_priorities(self):
        leads = rows("source_leads.csv")
        self.assertEqual(len(leads), len({r["lead"] for r in leads}))
        for r in leads:
            self.assertIn(r["status"], {"untested", "retry", "adopt", "added", "rejected", "needs owner"}, r)
            date.fromisoformat(r["last_checked"])
        known, entries = {r["iso3"] for r in rows("countries.csv")}, set(next_searches.possible(taxonomy()))
        for r in rows("search_elsewhere.csv"):
            self.assertIn(r["iso3"], known, r)
            self.assertIn(r["dimension"], {"modality", "treatment"}, r)
            date.fromisoformat(r["until"])
        for r in rows("search_priorities.csv"):
            self.assertIn(r["iso3"], known, r)
            self.assertIn(r["entry"], entries, r)
            int(r["rank"])


if __name__ == "__main__":
    unittest.main()
