import sys
import tempfile
import unittest
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "pipelines"), str(Path(__file__).resolve().parent)]

import anzctr  # noqa: E402
import insight  # noqa: E402
import umin  # noqa: E402
from books import sample_book  # noqa: E402
from common import country_lookup, taxonomy  # noqa: E402
from ctis import Known, near  # noqa: E402

TRIAL = ("TRIAL ID", "ACTRN", "STUDY TITLE", "SCIENTIFIC TITLE", "RELATED TRIAL RECORDS", "INTERVENTIONS", "STUDY TYPE", "PHASE", "ACTUAL START DATE", "ANTICIPATED START DATE", "RECRUITMENT STATUS", "RECRUITMENT COUNTRY")


def trial(**more):
    return {"study": "Interventional", "status": "Completed", "places": {"AUS"}, "codes": {anzctr.DRUGS}, "phase": "Phase 2", "title": "A", "formal": ""} | more


class Anzctr(unittest.TestCase):
    def test_reads_the_workbook(self):
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "x.xlsx"
        rows = anzctr.workbook(sample_book(path, {
            "TRIAL": [TRIAL, ("7", "ACTRN12616000000001", 0, "", "", "x", "Interventional", "Phase 1", "", "42370", "Completed", "Australia,Outside"),
                      ("8", "ACTRN12616000000002", "B", "", "", "x", "Interventional", "Phase 1", "42371.5", "42370", "Completed", ",Outside")],
            "INTERVENTION CODE": [("TRIAL ID", "INTERVENTION CODE"), ("7", "Treatment: Drugs"), ("7", "Prevention")],
            "COUNTRY OUTSIDE AUSTRALIA": [("TRIAL ID", "COUNTRY"), ("7", "New Zealand"), ("8", "Spain")],
            "ADDITIONAL TRIAL IDENTIFIERS": [("TRIAL ID", "ADDITIONAL TRIAL IDENTIFIERS"), ("7", "NCT01234567")],
            "HEALTH CONDITION": [("TRIAL ID", "HEALTH CONDITION"), ("7", "Asthma")]}, shared=["Shared title"]))
        a, b = anzctr.records(rows)
        self.assertEqual((a["title"], a["start"], a["a"], a["condition"], a["codes"], a["places"]), ("Shared title", "2016-01-01", "NCT01234567", "Asthma", {"Treatment: Drugs", "Prevention"}, {"AUS", "NZL"}))
        self.assertEqual((b["start"], b["places"]), ("2016-01-02", set()))

    def test_only_medicine_trials_in_the_two_countries(self):
        keep = anzctr.medicine_trial
        self.assertTrue(keep(trial()))
        self.assertFalse(keep(trial(status="Withdrawn")))
        self.assertFalse(keep(trial(places=set())))
        self.assertFalse(keep(trial(codes={"Behaviour"})))
        self.assertTrue(keep(trial(codes={"Prevention"}, title="A vaccine against malaria")))
        self.assertFalse(keep(trial(codes={"Prevention"}, title="A vaccine reminder", phase="Not Applicable")))

    def test_a_generic_title_needs_a_near_start(self):
        title = "A single ascending dose study in healthy volunteers"
        studies = [{"protocolSection": {"identificationModule": {"nctId": f"NCT0200{i:04d}", "briefTitle": t}, "statusModule": {"overallStatus": "COMPLETED", "startDateStruct": {"date": "2018-03"}}}}
                   for i, t in enumerate([title + " of AB1", *(f"Subject{i} and matter{i}" for i in range(50))])]
        known = Known(studies, country_lookup())
        r = {"id": "ACTRN1", "title": title, "formal": "", "a": "", "b": "", "note": ""}
        self.assertEqual([len(umin.missed([r | {"start": d}], known, set())) for d in ("2018-11-01", "2021-01-01")], [0, 1])
        self.assertTrue(near("", "2018-03"))

    def test_the_trend_itself_does_not_move(self):
        rules, years = taxonomy()["profile_rules"] | {"min_trials": 20}, list(range(2016, 2026))
        c = {"trends": {"started": [50] * 10}}
        plain, more = (insight.direction(x, None, rules, years) for x in (c, c | {"anzctr": {"total": 500, "started": [50] * 10}}))
        self.assertEqual((plain["headline"], plain["note"]), (more["headline"], more["note"]))
        self.assertIn("150 in the first three years and 150 in the last three", more["lines"][-1][0])


if __name__ == "__main__":
    unittest.main()
