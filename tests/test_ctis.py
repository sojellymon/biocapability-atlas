import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import ctis  # noqa: E402
import insight  # noqa: E402
import overview  # noqa: E402
from common import country_lookup, taxonomy  # noqa: E402

LOOKUP = country_lookup()
TITLE = "Apixaban for stroke prevention in dialysis patients with atrial fibrillation"


def study(nct, title, countries=("Iceland",), status="RECRUITING", kind="DRUG", other=()):
    return {"protocolSection": {
        "identificationModule": {"nctId": nct, "briefTitle": title, "secondaryIdInfos": [{"id": x} for x in other]},
        "statusModule": {"overallStatus": status},
        "armsInterventionsModule": {"interventions": [{"type": kind}]},
        "contactsLocationsModule": {"locations": [{"country": c} for c in countries]}}}


FILLER = [study(f"NCT{i:08}", f"Study {w} of inhaled {w}ol for {w}itis in adults") for i, w in enumerate(("alpha", "bravo", "delta", "gamma", "kappa", "sigma"))]


def extra(studies, title=TITLE, countries=("Iceland:4",), cites=()):
    known = ctis.Known([*FILLER, *studies], LOOKUP)
    number = "2024-511111-22"
    links = {number: known.linked(number, title) | set(cites)}
    return {k: c["extra"] for k, c in ctis.tally({number: {"ctTitle": title, "trialCountries": list(countries)}}, links, {number} if known.similar(title) else set(), known, LOOKUP).items()}


class Ctis(unittest.TestCase):
    def test_a_trial_on_no_other_register_counts(self):
        self.assertEqual(extra([]), {"ISL": 1})

    def test_the_same_trial_is_not_counted_twice(self):
        self.assertEqual(extra([study("NCT1", "Another name", other=["EU CT 2024-511111-22-00"])]), {"ISL": 0}, "cited there")
        self.assertEqual(extra([study("NCT00000099", "Another name")], cites=["NCT00000099"]), {"ISL": 0}, "cited here")
        self.assertEqual(extra([study("NCT1", TITLE.upper() + ".")]), {"ISL": 0}, "same title")
        self.assertEqual(extra([study("NCT1", "Stroke prevention with apixaban in patients on dialysis who have atrial fibrillation")]), {"ISL": 0}, "title reworded")

    def test_a_country_the_other_record_leaves_out_counts(self):
        self.assertEqual(extra([study("NCT1", TITLE, ("Norway",))], countries=("Iceland:4", "Norway:4")), {"ISL": 1, "NOR": 0})

    def test_a_trial_that_cites_its_parent_study_is_not_counted_twice(self):
        parent, itself = study("NCT00000098", "Iceland kidney screening programme", kind="OTHER"), study("NCT00000099", "Apixaban for stroke prevention in dialysis")
        self.assertEqual(extra([parent], cites=["NCT00000098"]), {"ISL": 1})
        self.assertEqual(extra([parent, itself], title="Iceland kidney screening and treatment programme, IKST: " + TITLE, cites=["NCT00000098"]), {"ISL": 0})

    def test_disagreement_on_whether_it_is_open_is_left_out(self):
        for status in ("TERMINATED", "COMPLETED", "UNKNOWN"):
            self.assertEqual(extra([study("NCT1", TITLE, status=status)]), {"ISL": 0})

    def test_a_cited_record_that_cannot_be_read_is_left_out(self):
        self.assertEqual(extra([], cites=["NCT77777777"]), {"ISL": 0})

    def test_placeholder_numbers_are_not_links(self):
        self.assertEqual(ctis.NCT.findall("NCT00000000 NCT20171863 NCT05679024"), ["NCT05679024"])

    def test_only_countries_where_it_is_open_now(self):
        self.assertEqual(extra([], countries=("Iceland:8", "Norway:5", "Spain:undefined", "Atlantis:4")), {"NOR": 1})


class Bands(unittest.TestCase):
    TAX = taxonomy()

    def band(self, trials, eu, started=50):
        c = {"trials": {"total": trials}, "ctis": {"open": eu, "extra": eu}, "trends": {"started": [started]}, "cells": {}, "regulatory": [], "decrs": {"sites": 1}}
        found = overview.band("X", c, self.TAX["overview"], self.TAX["coverage_min_trials"])
        return overview.rests_on_searching(found, found)

    def test_they_can_clear_the_doubt_over_few_open_trials(self):
        self.assertTrue(self.band(15, 4)["provisional"])
        enough = self.band(15, 5)
        self.assertNotIn("provisional", enough)
        self.assertEqual(enough["themes"]["research"]["eu_only"], 5)

    def test_they_never_raise_a_step(self):
        self.assertEqual(self.band(15, 5000)["themes"]["research"]["step"], self.band(15, 0)["themes"]["research"]["step"])
        self.assertEqual(self.band(50, 5000)["themes"], self.band(50, 0)["themes"])

    def test_the_profile_says_they_are_extra(self):
        rules = self.TAX["profile_rules"] | {"min_trials": 20}
        c = {"trials": {"total": 3}, "ctis": {"open": 2, "extra": 1}}
        text, sources = insight.research(c, None, rules)["lines"][-1]
        self.assertIn("1 more open trial authorised here", text)
        self.assertEqual(sources, ["ctis"])


if __name__ == "__main__":
    unittest.main()
