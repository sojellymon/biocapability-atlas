import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import insight  # noqa: E402
import umin  # noqa: E402
from common import country_lookup, taxonomy  # noqa: E402
from ctis import Known  # noqa: E402

TITLE = "Oral semaglutide against sitagliptin for weight in adults with type 2 diabetes"


def record(**more):
    return {"id": "UMIN000000001", "title": TITLE, "formal": "", "region": "Japan:", "condition": "Type 2 diabetes", "study": "Interventional", "kind": "Medicine:", "start": "2024/01/01",
            "a": "", "b": "", "note": "", "tested": "semaglutide"} | more


def study(title, nct="NCT01234567"):
    return {"protocolSection": {"identificationModule": {"nctId": nct, "briefTitle": title}, "statusModule": {"overallStatus": "COMPLETED"}}}


FILLER = [study(f"Another study about subject{i} and matter{i}", f"NCT0200{i:04d}") for i in range(50)]


class Umin(unittest.TestCase):
    def left(self, r, *studies, cited=()):
        return len(umin.missed([r], Known([*FILLER, *studies], country_lookup()), set(cited)))

    def test_reads_past_the_row_of_sections(self):
        head = [*umin.FIELDS.values(), "Interventions/Control_1", "Interventions/Control_2"]
        row = [str(i) for i in range(len(head))]
        got = list(umin.records([",".join("x" for _ in head), ",".join(head), ",".join(row)]))
        self.assertEqual((got[0]["id"], got[0]["tested"]), ("0", "11 | 12"))

    def test_stops_if_a_column_is_gone(self):
        with self.assertRaises(SystemExit):
            list(umin.records(["x", "Public title"]))

    def test_only_medicine_trials_in_japan(self):
        keep = umin.medicine_trial_in_japan
        self.assertTrue(keep(record()))
        self.assertTrue(keep(record(kind="Food:Medicine:", region="Japan:North America:")))
        self.assertFalse(keep(record(region="Asia(except Japan):")))
        self.assertFalse(keep(record(kind="Food:")))
        self.assertFalse(keep(record(kind="Gene:")))  # often a gene test, not a gene therapy
        self.assertFalse(keep(record(study="Observational")))

    def test_leaves_out_trials_on_the_other_register(self):
        self.assertEqual(self.left(record()), 1)
        self.assertEqual(self.left(record(a="NCT05555555")), 0)
        self.assertEqual(self.left(record(), cited=["UMIN000000001"]), 0)
        self.assertEqual(self.left(record(), study(TITLE)), 0)
        self.assertEqual(self.left(record(), study(TITLE.replace("adults", "people"))), 0)

    def test_tally(self):
        got = umin.tally([record(), record(start="2023/05/01")], [2023, 2024, 2025], taxonomy())
        self.assertEqual((got["total"], got["started"], got["area"]["metabolic"], got["modality"]["peptide"]), (2, [1, 1, 0], 2, 2))

    def test_the_trend_itself_does_not_move(self):
        rules, years = taxonomy()["profile_rules"] | {"min_trials": 20}, list(range(2016, 2026))
        c = {"trends": {"started": [50] * 10}}
        plain, more = (insight.direction(x, None, rules, years) for x in (c, c | {"umin": {"total": 900, "started": [200, 200, 200, 50, 50, 50, 50, 50, 25, 25]}}))
        self.assertEqual((plain["headline"], plain["note"]), (more["headline"], more["note"]))
        self.assertIn("600 in the first three years and 100 in the last three", more["lines"][-1][0])


if __name__ == "__main__":
    unittest.main()
