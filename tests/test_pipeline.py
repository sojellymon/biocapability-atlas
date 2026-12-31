import contextlib
import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import build  # noqa: E402
import common  # noqa: E402
import ctgov  # noqa: E402
import decrs  # noqa: E402
import ema  # noqa: E402
import who_uhc  # noqa: E402
from common import rows, taxonomy  # noqa: E402

TODAY = date(2026, 12, 31)
SHELF = taxonomy()["shelf_life_months"]


def ev(cls="official", src="a", when="2026-06-01", reviewed=""):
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
        self.assertEqual(tier(ev(when="")), "T3", "an undated record cannot rise above Signal")

    def test_review_does_not_change_a_tier(self):
        for item in (ev(), ev("proxy"), ev("announcement"), ev(when="")):
            self.assertEqual(tier(item), tier(item | {"reviewed_on": "2026-12-01"}))

    def test_lapsed(self):
        old = ev("announcement", when="2025-06-01")
        self.assertTrue(build.lapsed(old, TODAY, SHELF))
        self.assertEqual(tier(old), "T3")
        self.assertFalse(build.lapsed(ev(when=""), TODAY, SHELF), "undated is not the same as lapsed")

    def test_proxies(self):
        self.assertEqual(tier(ev("proxy")), "T3")
        self.assertEqual(tier(ev("proxy", "a"), ev("proxy", "a")), "T3", "same source is not independent")
        self.assertEqual(tier(ev("proxy", "a"), ev("proxy", "b")), "T2")
        self.assertEqual(tier(ev("proxy", "a"), ev("announcement", "b", "2025-06-01")), "T3", "stale one does not count")

    def test_confidence(self):
        self.assertEqual(build.score([ev()], False, TODAY, SHELF)["confidence"], "High")
        self.assertEqual(build.score([ev(when="2025-01-01")], False, TODAY, SHELF)["confidence"], "Medium")


def study(countries, drug="Drug X", condition="Asthma", phases=("PHASE2",), status="RECRUITING", kind="DRUG", sponsor="OTHER"):
    return {"protocolSection": {
        "statusModule": {"overallStatus": status}, "designModule": {"phases": list(phases)},
        "conditionsModule": {"conditions": [condition]},
        "armsInterventionsModule": {"interventions": [{"name": drug, "type": kind}]},
        "sponsorCollaboratorsModule": {"leadSponsor": {"class": sponsor}},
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

    def test_only_drug_and_biologic_trials_feed_the_counts(self):
        out, _ = ctgov.tally([
            study(["Egypt"], "CAR-T exercise class", kind="BEHAVIORAL", sponsor="INDUSTRY"),
            study(["Egypt"], "Tisagenlecleucel", kind="BIOLOGICAL", sponsor="INDUSTRY"),
            study(["Egypt"]),
        ])
        egypt = out["EGY"]
        self.assertEqual((egypt["total"], egypt["industry"], egypt["other"]), (2, 1, 1))
        self.assertEqual(egypt["modality"], {"cell_auto": 1})
        self.assertEqual(sum(egypt["phase"].values()), 2)


class Activity(unittest.TestCase):
    def test_bands(self):
        bands = taxonomy()["activity_bands"]
        got = build.activity({"modality": {"adc": 9, "vector": 10}, "area": {"cardio": 100}}, bands)
        self.assertEqual([got[k]["band"] for k in ("modality/adc", "modality/vector", "treatment/cardio")], [0, 1, 2])

    def test_trials_never_create_evidence_cells(self):
        atlas = build.build(TODAY)
        with_trials = [c for c in atlas["countries"].values() if c.get("activity")]
        self.assertGreater(len(with_trials), 100)
        curated = {r["iso3"] for r in rows("evidence.csv") + rows("searched.csv")}
        self.assertEqual({k for k, c in atlas["countries"].items() if c.get("cells")}, curated | set(ema.EEA))


class Ema(unittest.TestCase):
    def test_only_authorised_human_medicines_count(self):
        def med(area, status="Authorised", category="Human", generic="No", biosimilar="No"):
            return {"category": category, "medicine_status": status, "therapeutic_area_mesh": area, "generic": generic, "biosimilar": biosimilar}
        got = ema.tally([med("Psoriasis;Diabetes Mellitus"), med("Psoriasis", "Withdrawn"), med("Psoriasis", category="Veterinary"), med("", generic="Yes"),
                         med("Psoriasis", biosimilar="Yes")])
        self.assertEqual(got, {"total": 3, "area": {"immuno": 2, "metabolic": 1}, "copies": {"immuno": 1}})

    def test_fills_the_approved_axis_only(self):
        snap = {"source_id": "ema_medicines", "data_as_of": "2026-12-31", "countries": {"FRA": {"total": 1, "area": {"immuno": 1}, "copies": {}}}}
        (row,) = build.ema_evidence(snap)
        self.assertEqual((row["iso3"], row["item"], row["axis"], row["evidence_class"]), ("FRA", "immuno", "approved", "official"))
        self.assertEqual(len(set(ema.EEA)), 30)
        self.assertNotIn("GBR", ema.EEA)

    def test_eu_wide_approvals_are_marked_as_shared(self):
        cells = build.build(TODAY)["countries"]
        self.assertTrue(all(cells["LUX"]["cells"][k].get("shared") for k in cells["LUX"]["cells"]))
        self.assertFalse(any(c.get("shared") for c in cells["EGY"]["cells"].values()))


class Snapshots(unittest.TestCase):
    def test_a_shrunken_refresh_is_refused(self):
        snap = lambda n: {"countries": {"GBR": {"total": n}}}  # noqa: E731
        size = lambda cs: sum(c["total"] for c in cs.values())  # noqa: E731
        with tempfile.TemporaryDirectory() as d, mock.patch.object(common, "REFRESHED", Path(d)), \
                contextlib.redirect_stdout(io.StringIO()):
            common.save_refreshed("x.json", snap(100), size=size)
            with self.assertRaises(SystemExit):
                common.save_refreshed("x.json", snap(70), size=size)
            common.save_refreshed("x.json", snap(90), size=size)


class Decrs(unittest.TestCase):
    HEAD = "FIRM_NAME\tADDRESS\tOPERATIONS\n"

    def test_counts_sites_that_make_something(self):
        lines = [self.HEAD] + [f"Firm\t 1 Road, Town (OLD), Country ({c}) \t {ops} \n" for c, ops in (
            ("JOR", "API MANUFACTURE; MANUFACTURE"), ("JOR", "MANUFACTURE; PACK"), ("JOR", "ANALYSIS; LABEL"),
            ("ISR", "API MANUFACTURE"), ("USA", "MEDICATED ANIMAL FEED MANUFACTURE"))]
        self.assertEqual(decrs.tally(lines, {"JOR", "ISR", "USA"}), {
            "JOR": {"sites": 2, "api": 1, "other": 2}, "ISR": {"sites": 1, "api": 1, "other": 0}})

    def test_an_unknown_country_stops_the_import(self):
        with self.assertRaises(SystemExit):
            decrs.tally([self.HEAD, "Firm\tTown (XXX)\tMANUFACTURE\n"], {"JOR"})

    def test_counts_never_touch_a_cell(self):
        atlas = build.build(TODAY)
        self.assertGreater(atlas["countries"]["JOR"]["decrs"]["sites"], 0)
        for c in atlas["countries"].values():
            for cell in c.get("cells", {}).values():
                self.assertNotIn("fda_decrs", [e["source_id"] for e in cell["evidence"]])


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
