import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import build  # noqa: E402
import ctgov  # noqa: E402
import who_uhc  # noqa: E402
from common import taxonomy  # noqa: E402

TODAY = date(2026, 12, 31)
SHELF = taxonomy()["shelf_life_months"]


def ev(cls="official", src="a", when="2026-06-01", reviewed="2026-12-01"):
    return {"evidence_class": cls, "source_id": src, "record_date": when, "reviewed_on": reviewed}


def tier(*items, searched=False):
    return build.score(list(items), searched, TODAY, SHELF)["tier"]


class Scoring(unittest.TestCase):
    def test_not_assessed_differs_from_searched_and_empty(self):
        self.assertEqual(tier(), "NA")
        self.assertEqual(tier(searched=True), "T0")

    def test_official(self):
        self.assertEqual(tier(ev()), "T1")
        self.assertEqual(tier(ev(when="2023-01-01")), "T2", "lapsed record drops a tier")
        self.assertEqual(tier(ev(reviewed="")), "T3", "unchecked never confirms")
        self.assertEqual(tier(ev(when="")), "T3", "undated never confirms")

    def test_proxies(self):
        self.assertEqual(tier(ev("proxy")), "T3")
        self.assertEqual(tier(ev("proxy", "a"), ev("proxy", "a")), "T3", "same source is not independent")
        self.assertEqual(tier(ev("proxy", "a"), ev("proxy", "b")), "T2")
        self.assertEqual(tier(ev("proxy", "a"), ev("announcement", "b", "2025-06-01")), "T3", "stale one does not count")

    def test_confidence(self):
        self.assertEqual(build.score([ev()], False, TODAY, SHELF)["confidence"], "High")
        self.assertEqual(build.score([ev(when="2025-01-01")], False, TODAY, SHELF)["confidence"], "Medium")


def study(countries, drug="Drug X", condition="Asthma", phases=("PHASE2",), status="RECRUITING"):
    return {"protocolSection": {
        "statusModule": {"overallStatus": status}, "designModule": {"phases": list(phases)},
        "conditionsModule": {"conditions": [condition]},
        "armsInterventionsModule": {"interventions": [{"name": drug}]},
        "contactsLocationsModule": {"locations": [{"country": c} for c in countries]}}}


class Trials(unittest.TestCase):
    def test_tally(self):
        out, unknown = ctgov.tally([
            study(["United Kingdom", "United Kingdom", "South Korea"], "tisagenlecleucel", "B-cell Lymphoma"),
            study(["Korea, Republic of", "Atlantis"], phases=("PHASE2", "PHASE3"), status="ACTIVE_NOT_RECRUITING"),
            study([]),
        ])
        self.assertEqual(out["GBR"]["total"], 1, "two UK sites are one trial")
        self.assertEqual((out["KOR"]["total"], out["KOR"]["recruiting"]), (2, 1))
        self.assertEqual(out["GBR"]["modality"], {"cell_auto": 1})
        self.assertEqual(out["GBR"]["area"], {"haem_onc": 1})
        self.assertEqual(out["KOR"]["phase"]["PHASE3"], 1)
        self.assertEqual(unknown, {"Atlantis": 1})


class Uhc(unittest.TestCase):
    def test_latest_year_wins_and_regions_are_dropped(self):
        recs = [{"SpatialDim": "GBR", "TimeDim": y, "NumericValue": v} for y, v in ((2021, 80.4), (2019, 70.0))]
        recs.append({"SpatialDim": "EUR", "TimeDim": 2021, "NumericValue": 79})
        self.assertEqual(who_uhc.latest(recs, {"GBR"}), {"GBR": {"value": 80, "year": 2021}})


class Build(unittest.TestCase):
    def test_repository_data_builds(self):
        atlas = build.build(TODAY)
        self.assertIn("MHRA", [r["authority"] for r in atlas["countries"]["GBR"]["regulatory"]])
        self.assertNotIn("ihme_gbd", atlas["sources"])

    def test_blocked_source_is_rejected(self):
        bad = {"iso3": "GBR", "source_id": "ihme_gbd"}
        with self.assertRaises(SystemExit):
            build.validate([], [], [bad], taxonomy(), {"GBR"}, {"ihme_gbd": {"status": "blocked"}})


if __name__ == "__main__":
    unittest.main()
