import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import insight  # noqa: E402
import published_trials as pt  # noqa: E402
from common import country_lookup, taxonomy  # noqa: E402

LOOKUP = country_lookup()
NAMES = {iso3: pt.re.compile(rf"\b{name}\b", pt.re.I) for name, iso3 in LOOKUP.items() if iso3 in ("UGA", "IRN", "EGY")}


def paper(title, abstract, *places, day="2026-01-01", doi="10.1/x"):
    authors = [{"authorAffiliationDetailsList": {"authorAffiliation": [{"affiliation": f"A Hospital, A City, {p}."}]}} for p in places]
    return {"id": "1", "source": "MED", "doi": doi, "title": title, "abstractText": abstract, "firstPublicationDate": day, "authorList": {"author": authors}}


class PublishedTrials(unittest.TestCase):
    def ids(self, title, abstract, register="irct"):
        return sorted(pt.read([(register, paper(title, abstract, "Iran"))], {"metformin"}))

    def test_a_medicine_trial_counts_once_however_many_papers(self):
        got = pt.read([("irct", paper("Metformin in X: a randomised trial", "IRCT20200101045000N1", "Iran"))] * 2, {"metformin"})
        self.assertEqual([len(t["papers"]) for t in got.values()], [2])

    def test_leaves_out_what_is_not_a_missing_medicine_trial(self):
        number = "IRCT20200101045000N1"
        self.assertEqual(self.ids("Metformin: a randomised trial", number), [number])
        self.assertEqual(self.ids("Exercise: a randomised trial", number), [])
        self.assertEqual(self.ids("Metformin: a systematic review of randomised trials", number), [])
        self.assertEqual(self.ids("Metformin: a randomised trial", f"{number} and NCT01234567"), [])
        self.assertEqual(self.ids("Metformin: a randomised trial", f"{number} and IRCT20200101045000N2"), [])

    def test_words_are_learnt_from_what_sponsors_call_a_drug(self):
        named = [{"type": "DRUG", "name": "Metformin diet"}] * 5 + [{"type": "BEHAVIORAL", "name": "diet"}] * 5
        self.assertEqual(pt.medicine_words(named), {"metformin"})

    def test_country(self):
        self.assertEqual(pt.place("IRN", {"IRN", "EGY"}, "", NAMES), "IRN")
        self.assertEqual(pt.place("IRN", {"EGY"}, "", NAMES), "EGY")
        self.assertEqual(pt.place("", {"UGA", "GBR"}, "Malaria in eastern Uganda", NAMES), "UGA")
        self.assertEqual(pt.place("", {"UGA", "GBR"}, "Malaria", NAMES), "")

    def test_addresses(self):
        p = paper("", "", "P.R. China", "Iran. Electronic address: a@b.ir", "Massachusetts")
        self.assertEqual(pt.author_countries(p, LOOKUP), {"CHN", "IRN"})

    def test_tally_lists_the_newest_papers(self):
        trials = pt.read([("irct", paper("Metformin in diabetes: a randomised trial", f"IRCT2020010104500{i:02d}N1", "Iran", day=f"2026-01-{i + 1:02d}")) for i in range(12)], {"metformin"})
        c = pt.tally(trials, LOOKUP, NAMES, taxonomy())["IRN"]
        self.assertEqual((c["total"], c["area"]["metabolic"], len(c["latest"]), c["latest"][0]["date"]), (12, 12, 10, "2026-01-12"))

    def test_spans_cover_the_period_without_overlap(self):
        self.assertEqual(pt.months("2025-01-01", "2025-12-31", 6), [("2025-01-01", "2025-06-30"), ("2025-07-01", "2025-12-31")])
        self.assertEqual(pt.months("2024-12-01", "2025-06-30", 6), [("2024-12-01", "2024-12-31"), ("2025-01-01", "2025-06-30")])

    def test_the_profile_keeps_them_apart(self):
        rules = taxonomy()["profile_rules"] | {"min_trials": 20}
        got = insight.research({"trials": {"total": 3}, "published_trials": {"total": 175}}, None, rules)
        self.assertEqual((got["headline"], got["lines"][-1][1]), ("3 open trials", ["epmc_trials"]))


if __name__ == "__main__":
    unittest.main()
