import contextlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import bands  # noqa: E402
import build  # noqa: E402
import common  # noqa: E402
import ctgov  # noqa: E402
import decrs  # noqa: E402
import download  # noqa: E402
import ema  # noqa: E402
import ema_sites  # noqa: E402
import eurostat  # noqa: E402
import oecd  # noqa: E402
import fda_approvals  # noqa: E402
import fda_biologics  # noqa: E402
import fda_labels  # noqa: E402
import income  # noqa: E402
import insight  # noqa: E402
import openalex  # noqa: E402
import overview  # noqa: E402
import population  # noqa: E402
import trade  # noqa: E402
import modalities  # noqa: E402
import reasons  # noqa: E402
import trends  # noqa: E402
import who_ncd  # noqa: E402
import who_pq  # noqa: E402
import who_stats  # noqa: E402
import who_uhc  # noqa: E402
from common import matcher, rows, taxonomy  # noqa: E402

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

    def test_years_a_study_covers(self):
        years = lambda text: build.study_years({"summary": text, "record_date": "2026-05-01"})  # noqa: E731
        self.assertEqual(years("A 2026 study covers 12 patients between May 2009 and June 2020."), [2009, 2020])
        self.assertEqual(years("One clinic treated 2,018 patients in 2024; published 2026."), [2024, 2024])
        self.assertEqual(years("Patients were treated after July 2016."), [2016, None])
        self.assertIsNone(years("A 2026 study covers 12 patients; published 2026, dates of care not given in the abstract."))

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
    def test_registry_spelling_is_the_commonest_one(self):
        self.assertEqual(ctgov.spellings([{"value": "Turkey", "studiesCount": 2}, {"value": "Turkey (Türkiye)", "studiesCount": 9}, {"value": "Atlantis", "studiesCount": 50}]), {"TUR": "Turkey (Türkiye)"})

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


class Tags(unittest.TestCase):
    def tags(self, group, text):
        return {k for k, rx in matcher(taxonomy()[group]).items() if rx.search(text)}

    def test_areas(self):
        for text, want in [
            ("Essential Thrombocythemia", {"haem_onc"}),
            ("Respiratory Depression", set()),
            ("Retinoblastoma", set()),
            ("Differentiated Thyroid Carcinoma", {"solid_onc"}),
            ("NSCLC", {"solid_onc"}),
            ("Hepatitis B", {"infect"}),
            ("Hepatitis, Autoimmune", {"immuno"}),
            ("Bronchopulmonary Dysplasia", {"resp"}),
            ("Healthy Volunteers", set()),
        ]:
            with self.subTest(text):
                self.assertEqual(self.tags("areas", text), want)

    def test_modalities(self):
        for text, want in [
            ("Trastuzumab deruxtecan", {"mab_mamm", "adc"}),
            ("Tabelecleucel", {"cell_allo"}),
            ("Ciltacabtagene, cilta-cel", {"cell_auto"}),
            ("Autologous Tolerogenic Dendritic cells", {"cell_auto"}),
            ("177Lu-PSMA-617", {"radio"}),
            ("18F-FDG", set()),
            ("Fludeoxyglucose F-18", set()),
            ("Pembrolizumab", {"mab_mamm"}),
            ("Metformin", set()),
        ]:
            with self.subTest(text):
                self.assertEqual(self.tags("modalities", text), want)


def country(total=0, industry=0, area=None, cells=None, **more):
    return {"name": "X", "regulatory": [], "cells": cells or {}, **more,
            "trials": {"total": total, "recruiting": 0, "industry": industry, "other": 0, "phase": {}, "modality": {}, "area": area or {}}}


class Profile(unittest.TestCase):
    TAX = taxonomy()
    RULES = TAX["profile_rules"] | {"min_trials": TAX["coverage_min_trials"]}

    def test_every_country_gets_every_question(self):
        for c in (country(), country(500, 400, {"infect": 100}), {"name": "Y", "regulatory": []}):
            p = insight.profile(c, insight.average({"A": country(100, 50, {"infect": 5})}), self.TAX)
            self.assertEqual(list(p), list(self.TAX["profile_questions"]))
            for answer in p.values():
                self.assertTrue(answer["headline"] and answer["note"] and answer["lines"])

    def test_average_pools_every_listing(self):
        avg = insight.average({"A": country(90, 90, {"infect": 9}), "B": country(10, 0, {"infect": 1}), "C": {"name": "C"}})
        self.assertEqual((avg["industry"], avg["area"]["infect"]), (0.9, 0.1))

    def test_spread_leaves_out_countries_with_too_few_trials(self):
        few, enough = country(total=19), country(total=40, industry=10)
        enough["trials"]["modality"] = {"mab_mamm": 8}
        got = insight.spread({"AAA": few, "BBB": enough}, {"min_trials": 20})
        self.assertEqual(list(got), ["BBB"])
        self.assertEqual((got["BBB"]["industry"], got["BBB"]["mab"]), (0.25, 0.2))

    def test_typical_is_the_middle_country_of_a_big_enough_region(self):
        rules = {"min_trials": 20, "region_countries": 3}
        shares = {"A": 10, "B": 20, "C": 90}
        all_ = {k: country(100, n, region="R") for k, n in shares.items()} | {"D": country(5000, 5000, region="S"), "E": country(19, 19, region="R")}
        typ = insight.typical(all_, rules)
        self.assertEqual(typ["R"]["industry"], {"value": 0.2, "countries": 3})  # E has too few trials to count
        self.assertNotIn("S", typ)
        self.assertEqual(insight.usual(typ, all_["A"], "industry"), (0.2, "in this region", 3))
        self.assertEqual(insight.usual(typ, all_["D"], "industry")[1], "worldwide")
        self.assertIn("Typical country in this region: 20%", insight.research(all_["A"], typ, rules)["note"])

    def test_standing_out_needs_trials_and_share(self):
        avg = {"area": {"infect": 0.1, "rare": 0.1}, "modality": {}}
        found = lambda n, area: [s["key"] for s in insight.standouts(country(n, 0, area)["trials"], avg, self.RULES)]  # noqa: E731
        self.assertEqual(found(60, {"infect": 10, "rare": 9}), ["infect"])  # 10 trials and 1.7 times; 9 is too few
        self.assertEqual(found(100, {"infect": 14}), [])  # 1.4 times
        self.assertEqual(found(19, {"infect": 19}), [])  # too few trials in all

    def test_standing_out_also_needs_distance_from_peers(self):
        rules = self.RULES | {"region_countries": 3}
        places = {k: country(100, 0, {"infect": n}, region="R") for k, n in {"A": 30, "B": 31, "C": 32, "D": 60}.items()}
        typ, avg = insight.typical(places, rules), {"area": {"infect": 0.1}, "modality": {}}
        out = lambda k: insight.standouts(places[k]["trials"], avg, rules, insight.peer_shares(typ, places[k])[0])  # noqa: E731
        self.assertEqual(typ["R"]["shares"]["area/infect"], 0.315)
        self.assertEqual((out("A"), len(out("D"))), ([], 1), "three times the pooled share, but normal for the region")

    def test_support_rates_the_evidence_with_a_reason(self):
        cell = lambda t: {"tier": t, "evidence": [ev() | {"lapsed": False}]}  # noqa: E731
        made = lambda *tiers: {f"modality/{m}/commercial_ds": cell(t) for m, t in zip(("adc", "mrna", "vector", "gene"), tiers)}  # noqa: E731
        rate = lambda c: {q: a.get("support") for q, a in insight.profile(c, insight.average({"A": country(100, 50, {"infect": 5})}), self.TAX).items()}  # noqa: E731
        self.assertEqual([rate(country(n))["research"] for n in (0, 19, 20, 100)], [None, "thin", "partly", "well"])
        self.assertEqual([rate(country(cells=made(*t)))["manufacturing"] for t in ((), ("T3",), ("T1", "T3", "T3"), ("T1",), ("T1", "T1", "T2", "T3"))], [None, "thin", "partly", "partly", "well"])
        approved = {f"treatment/{a}/approved": cell("T1") for a in self.TAX["areas"]}
        self.assertEqual(rate(country(cells=approved))["treatment"], "thin", "approval lists are not access")
        self.assertEqual(rate(country(cells={f"treatment/{a}/available": cell("T3") for a in self.TAX["areas"]}))["treatment"], "partly")
        self.assertEqual(rate(country(cells={f"treatment/{a}/available": cell("T2") for a in self.TAX["areas"]}))["treatment"], "well")

    def test_a_small_change_in_trials_is_not_a_trend(self):
        self.assertFalse(insight.clear([10] * 7 + [12] * 3))  # 30 against 36
        self.assertTrue(insight.clear([100] * 7 + [120] * 3))  # the same ratio on ten times as many
        self.assertTrue(insight.clear([10] * 7 + [0] * 3))
        got = insight.direction({"trends": {"started": [10] * 7 + [12] * 3}}, None, self.RULES, list(range(2016, 2026)))
        self.assertEqual(got["headline"], "No clear change")
        self.assertIn("chance", got["lines"][0][0])

    def test_no_percentages_below_the_minimum(self):
        answer = insight.research(country(19, 10), None, self.RULES)
        self.assertEqual(answer["status"], "thin")
        self.assertNotIn("%", " ".join(text for text, _ in answer["lines"]) + answer["headline"] + answer["note"])

    def test_shared_approvals_are_not_a_countrys_own_evidence(self):
        cell = {"tier": "T1", "shared": True, "evidence": [ev(src="ema_medicines")]}
        c = country(cells={"treatment/infect/approved": cell})
        self.assertEqual(insight.certainty(c, self.TAX)["status"], "none")
        self.assertIn("EU-wide", insight.treatment(c, self.TAX, {"total": 5})["lines"][0][0])

    def test_studies_say_how_old_their_care_is(self):
        study = lambda url, years: ev("proxy", "x", "2026-05-01") | {"record_url": url, "lapsed": False, "years": years}  # noqa: E731
        cell = {"tier": "T2", "evidence": [study("a", [2009, 2020]), study("b", [2020, 2025]), study("c", None), study("d", [2016, None])]}
        said = " ".join(text for text, _ in insight.treatment(country(cells={"treatment/renal/deliverable": cell}), self.TAX, None)["lines"])
        self.assertIn("4 of the records are published studies", said)
        self.assertIn("for 3 of them, and 1 of those covers nothing from the five years before", said)

    def test_impossible_stages_are_not_counted(self):
        self.assertEqual(insight.stages(self.TAX, "sm_api"), ["clinical_ds", "commercial_ds"])
        self.assertIn("of 100 ", insight.certainty(country(), self.TAX)["lines"][0][0] + insight.certainty(country(), self.TAX)["headline"] + " ")

    def test_older_treatment_records_are_counted_apart(self):
        old = ev("proxy", "who_ncd", "2021-12-31") | {"lapsed": True}
        cells = {"treatment/cardio/available": {"tier": "T3", "evidence": [old]}}
        got = insight.treatment(country(cells=cells), self.TAX, None)
        self.assertEqual((got["status"], got["headline"]), ("thin", "Approved: not collected; available: older records; deliverable: not collected"))
        self.assertIn("2021 survey", got["lines"][0][0])
        self.assertIn("Approved: EU-wide list; available: older records", insight.treatment(country(cells=cells), self.TAX, {"total": 5})["headline"])
        cells["treatment/infect/available"] = {"tier": "T3", "evidence": [ev("proxy") | {"lapsed": False}]}
        cells["treatment/renal/available"] = {"tier": "T3", "evidence": [ev("proxy", when="") | {"lapsed": False}]}
        got = insight.treatment(country(cells=cells), self.TAX, None)
        self.assertEqual(got["parts"][1]["text"], "Current records in 1 of 14 disease areas, older ones in 2 more", "an undated record is not current")

    def test_an_approval_list_never_counts_towards_access(self):
        listed = {"total": 900, "placed": 800, "regulator": "Agency", "source_id": "x"}
        cells = {f"treatment/{a}/approved": {"tier": "T1", "evidence": [ev() | {"lapsed": False}]} for a in self.TAX["areas"]}
        got = insight.treatment(country(cells=cells, approvals=listed), self.TAX, None)
        self.assertEqual([p["text"] for p in got["parts"]], ["900 medicines listed by Agency", "Not assessed yet", "Not assessed yet"])
        self.assertNotIn("14", got["headline"])

    def test_the_transitional_list_is_a_label_of_its_own(self):
        c = {"name": "Z", "regulatory": [], "transitional": {"authority": "Agency", "source_id": "who_twla"}}
        self.assertEqual(insight.regulator(c)["headline"], "On WHO's transitional list")
        self.assertEqual(insight.regulator({"name": "Z", "regulatory": []})["headline"], "Not on a WHO list")
        table = [{"iso3": "BRA", "authority": "ANVISA", "source_id": "who_twla", "data_as_of": "2025-12"}]
        self.assertEqual(list(build.transitional(table, date(2027, 3, 31))), ["BRA"])
        self.assertEqual(build.transitional(table, date(2027, 4, 1)), {}, "WHO's list ends on 31 March 2027")

    def test_trials_and_empty_searches_are_not_manufacturing(self):
        c = country(500, 1, cells={"modality/vaccine/commercial_dp": {"tier": "T0", "evidence": []}})
        answer = insight.manufacturing(c, self.TAX)
        self.assertEqual(answer["status"], "none")
        self.assertIn("not proof of absence", answer["lines"][0][0])


class Overview(unittest.TestCase):
    TAX = taxonomy()
    RULES = TAX["overview"]

    def make(self, trials, sites=0, cells=None, **more):
        return country(trials, 0, cells=cells, decrs={"sites": sites}, **more)

    def band(self, c, iso3="X"):
        return overview.band(iso3, c, self.RULES, self.TAX["coverage_min_trials"])

    def test_settings_fit_together(self):
        self.assertEqual(sum(self.RULES["weights"].values()), 100)
        self.assertEqual(len(self.RULES["cuts"]) + 1, len(self.RULES["bands"]))
        self.assertEqual(set(self.RULES["weights"]), set(self.RULES["labels"]))

    def test_thin_evidence_gives_no_band_and_never_a_low_one(self):
        for c in (self.make(19, 500), self.make(5000), self.make(0)):
            found = self.band(c)
            self.assertIsNone(found["band"])
            self.assertTrue(found["why"])
        self.assertIsNone(self.band(self.make(5000, 500), "PRI")["band"])

    def test_trials_started_over_ten_years_can_stand_in_for_open_ones(self):
        few = lambda started: self.make(3, 500, trends={"started": [started] + [0] * 9})  # noqa: E731
        self.assertIsNone(self.band(few(19))["band"])
        found = overview.rests_on_searching(self.band(few(20)), self.band(few(20)))
        self.assertEqual((found["themes"]["research"]["step"], found["themes"]["research"]["started"], found["provisional"]), (0, 20, True))
        self.assertIsNotNone(found["band"])
        self.assertNotIn("started", self.band(self.make(20, 500, trends={"started": [99] * 10}))["themes"]["research"], "open trials are enough")
        self.assertNotIn("provisional", overview.rests_on_searching(self.band(few(19)), self.band(few(19))))
        self.assertIsNone(self.band(self.make(3, 0, trends={"started": [20] * 10}))["band"], "a manufacturing record is still needed")

    def test_trials_never_count_as_manufacturing(self):
        self.assertNotIn("manufacturing", self.band(self.make(9999))["themes"])

    def test_an_unlisted_regulator_is_left_out_not_counted_as_zero(self):
        c = self.make(2000, 150, openalex={"modality": {"mab": 1500}})
        self.assertEqual(self.band(c)["band"], 4)
        self.assertNotIn("regulator", self.band(c)["themes"])

    def test_signals_count_half_and_shared_approvals_not_at_all(self):
        cell = lambda tier, **more: {"tier": tier, "evidence": [ev()], **more}  # noqa: E731
        self.assertEqual(overview.modalities({"modality/a/x": cell("T3"), "modality/a/y": cell("T1"), "modality/b/x": cell("T3")}), 1.5)
        self.assertEqual(overview.modalities({"modality/a/x": cell("T1", shared=True), "treatment/infect/approved": cell("T1"), "modality/c/x": {"tier": "T0", "evidence": []}}), 0)

    def test_size_can_raise_a_step_but_never_lower_one(self):
        step = lambda people, theme, **more: self.band(self.make(500, 10, openalex={"modality": {"a": 400}}, **more, **({"population": {"value": people}} if people else {})))["themes"][theme]  # noqa: E731
        self.assertEqual((step(None, "research")["step"], step(None, "manufacturing")["step"]), (3, 2))
        self.assertEqual((step(10**6, "research")["step"], step(10**6, "manufacturing")["step"]), (3.5, 3))
        self.assertTrue(step(10**6, "research")["raised"])
        for theme, plain in (("research", 3), ("manufacturing", 2)):
            self.assertEqual(step(10**10, theme)["step"], plain, "a large population takes nothing away")
            self.assertNotIn("raised", step(10**10, theme))

    def test_a_band_resting_on_searches_by_hand_is_marked(self):
        def both(source, sites):
            papers = [ev("proxy", source), ev("proxy", source + "2")]  # two that agree: as strong as a hand search gets without a regulator
            cell = build.score(papers, False, TODAY, SHELF) | {"evidence": papers}
            c = self.make(500, sites, {f"modality/{m}/x": cell for m in "abcde"})
            return overview.rests_on_searching(self.band(c), self.band(build.evenly_gathered(c, {"auto", "auto2"}, TODAY, SHELF)))
        self.assertNotIn("without_searches", both("auto", 0))
        self.assertIsNone(both("hand", 0)["without_searches"])
        self.assertLess(both("hand", 1)["without_searches"], both("hand", 1)["band"])
        self.assertNotIn("without_searches", both("hand", 999), "sites alone give the same band")

    def test_an_official_record_in_date_counts_however_it_was_found(self):
        def kept(cls, day):
            c = {"cells": {"modality/a/x": {"tier": "T1", "evidence": [ev(cls, "hand", day)]}}}
            return build.evenly_gathered(c, {"auto"}, TODAY, SHELF)["cells"]["modality/a/x"]
        fresh = TODAY.isoformat()
        self.assertEqual((kept("official", fresh)["tier"], len(kept("official", fresh)["evidence"])), ("T1", 1))
        for cls, day in (("official", "2015-01-01"), ("official", ""), ("proxy", fresh), ("announcement", fresh)):
            self.assertEqual(kept(cls, day)["evidence"], [], (cls, day))

    def test_every_band_can_be_reached_and_no_total_is_published(self):
        low = self.make(20, 1, uhc={"value": 30, "year": 2023})
        top = self.make(9999, 999, regulatory=[{"status": "WLA"}], uhc={"value": 90, "year": 2023}, openalex={"modality": {"a": 9999}})
        self.assertEqual((self.band(low)["band"], self.band(top)["band"]), (0, 4))
        self.assertEqual(set(self.band(top)), {"band", "themes"})

    def test_a_band_near_a_cut_off_is_borderline_unless_it_is_provisional(self):
        # Research and manufacturing weigh the same, so steps 3 and 3 give 3.0: clear of 2.8 and 3.4.
        clear = self.make(500, 50, openalex={"modality": {"a": 400}})
        self.assertFalse({"provisional", "borderline"} & set(overview.rests_on_searching(self.band(clear), self.band(clear))))
        edge = self.make(20, 10, openalex={"modality": {"a": 20}})  # steps 1 and 2 give 1.5, on the cut-off
        found = overview.rests_on_searching(self.band(edge), self.band(edge))
        self.assertEqual((found["band"], found["near"], found["borderline"]), (1, 0, True))
        self.assertNotIn("provisional", found)
        both = overview.rests_on_searching(self.band(edge), {"band": 0})
        self.assertEqual((both["near"], both["provisional"]), (0, True))
        self.assertNotIn("borderline", both, "one label, and provisional comes first")

    def test_band_moves_name_their_cause(self):
        at = lambda band, step, **figures: {"band": band, "themes": {"manufacturing": {"step": step, **figures}}}  # noqa: E731
        why = lambda a, b, mark="r": bands.compare({"rules": "r", "countries": {"X": a}}, {"X": b}, mark, TODAY)  # noqa: E731
        self.assertEqual(why(at(1, 1, modalities=1), at(1, 2, modalities=2)), [], "no move, no entry")
        found = why(at(1, 1, modalities=1, sites=3), at(2, 2, modalities=3, sites=3))[0]
        self.assertEqual((found["from"], found["to"], found["kind"], found["figures"]), (1, 2, "evidence", ["modalities with a manufacturing record: 1 to 3"]))
        self.assertEqual(why(at(1, 1, modalities=1), at(2, 2, modalities=1))[0]["figures"], ["stronger manufacturing records"])
        self.assertEqual(why(at(1, 1, sites=1), at(2, 2, sites=99))[0]["kind"], "figures")
        self.assertEqual(why(at(1, 1, modalities=1), at(2, 2, modalities=3), "new")[0]["kind"], "rules")
        gained = bands.compare({"rules": "r", "countries": {"X": {"band": None, "themes": {}}}}, {"X": at(1, 1, modalities=2)}, "r", TODAY)[0]
        self.assertEqual(gained["figures"], ["modalities with a manufacturing record: 2, now enough to count"], "no earlier figure was kept, so none is given")

    def test_pull_requests_side_by_side_log_their_own_moves(self):
        at = lambda band, made, trials=5: {"band": band, "themes": {"manufacturing": {"step": made, "modalities": made}, "research": {"step": 1, "trials": trials}}}  # noqa: E731
        base = {"rules": "r", "countries": {"X": at(1, 1), "Y": at(1, 1)}, "moves": []}
        pull = lambda saved, mark="r", **new: bands.record(saved, saved["countries"] | new, mark, TODAY)  # noqa: E731
        said = lambda s: [(m["iso3"], m["from"], m["to"], m["figures"]) for m in s["moves"]]  # noqa: E731
        count = lambda a, b: [f"modalities with a manufacturing record: {a} to {b}"]  # noqa: E731
        x, y = pull(base, X=at(2, 2)), pull(base, Y=at(2, 2))
        for files in ([x, y], [y, x]):
            both = bands.replay(base, files)
            self.assertEqual(sorted(said(both)), [("X", 1, 2, count(1, 2)), ("Y", 1, 2, count(1, 2))])
            self.assertEqual(both["countries"], {"X": at(2, 2), "Y": at(2, 2)})
            self.assertEqual(pull(both), {}, "nothing left to log")
        # Built on top of another: found whatever the file names, newest first.
        later = pull(bands.replay(base, [x]), X=at(3, 3))
        self.assertEqual(said(bands.replay(base, [later, x])), [("X", 2, 3, count(2, 3)), ("X", 1, 2, count(1, 2))])
        # Two changed the same country: the first counts, and the next run logs the rest with its cause.
        same = bands.replay(base, [x, pull(base, X=at(2, 2, 5))])
        self.assertEqual(said(same), [("X", 1, 2, count(1, 2))])
        rest = pull(same, X=at(3, 4))["moves"][0]
        self.assertEqual((rest["from"], rest["to"], rest["kind"], rest["figures"]), (2, 3, "evidence", count(2, 4)))
        # A refresh changed another theme in the meantime: both stay.
        fresh = base | {"countries": base["countries"] | {"X": at(1, 1, 9)}}
        self.assertEqual(bands.replay(fresh, [x])["countries"]["X"], at(2, 2, 9))
        # A change of rules is kept, and evidence written beside it does not undo that.
        rules = pull(base, "new", Y=at(2, 2))
        self.assertEqual((rules["moves"][0]["kind"], bands.replay(base, [rules, x])["rules"]), ("rules", "new"))

    def test_the_saved_band_log_adds_up(self):
        saved = bands.load()
        for f in bands.FOLDER.glob("*.json"):
            self.assertLessEqual(set(json.loads(f.read_text(encoding="utf-8"))["countries"]), set(saved["countries"]), f.name)
        self.assertEqual([m["date"] for m in saved["moves"]], sorted((m["date"] for m in saved["moves"]), reverse=True))


class Trends(unittest.TestCase):
    RULES = Profile.RULES

    def test_window_holds_ten_full_years(self):
        self.assertEqual(trends.window("2026-12-29"), list(range(2016, 2026)))
        self.assertEqual(trends.window("2027-01-03")[-1], 2026)

    def test_a_trial_counts_once_per_country(self):
        every, home = trends.tally([study(["Egypt", "Egypt", "Atlantis"], "x"), study(["Egypt", "Egypt"]), study(["Egypt", "Kenya"])], common.country_lookup())
        self.assertEqual((every, home), ({"EGY": 3, "KEN": 1}, {"EGY": 1}))  # a site in an unknown place is still a site elsewhere

    def test_reliance_names_the_largest_supplier_and_flags_hubs(self):
        flow = lambda value, *partners: {"years": {"2024": {"value": value}}, "partner_count": len(partners), "partners": [{"iso3": k, "value": v} for k, v in partners]}  # noqa: E731
        trade = {"years": ["2023", "2024"], "countries": {
            "AAA": {"vaccine": {"imports": flow(2000, ("HUB", 1200), ("MKR", 500), ("X", 200), ("Y", 100))}, "blood": {"imports": flow(999, ("MKR", 999))}, "packed": {"imports": flow(5000, ("MKR", 5000))}, "cell": {"exports": flow(9999, ("X", 9999))}},
            "HUB": {"vaccine": {"imports": flow(60, ("MKR", 60)), "exports": flow(100, ("AAA", 100))}},
            "MKR": {"packed": {"imports": flow(1, ("X", 1)), "exports": flow(5000, ("AAA", 5000))}}}}
        got = insight.reliance("AAA", trade, common.taxonomy()["profile_rules"])
        self.assertEqual(got, {"vaccine": {"supplier": "HUB", "share": 0.6, "three": 0.95, "suppliers": 4, "passes": True},
                               "packed": {"supplier": "MKR", "share": 1.0, "three": 1.0, "suppliers": 1, "passes": False}})
        self.assertEqual(insight.reliance("ZZZ", trade, common.taxonomy()["profile_rules"]), {})

    def test_dependents_are_the_same_figures_from_the_suppliers_side(self):
        r = lambda supplier, share: {"vaccine": {"supplier": supplier, "share": share, "passes": True}}  # noqa: E731
        countries = {"A": {"name": "Zed", "reliance": r("S", 0.5)}, "B": {"name": "Abe", "reliance": r("S", 0.9)}, "C": {"name": "Cob", "reliance": r("S", 0.49)}, "S": {"name": "Sup"}}
        self.assertEqual(insight.dependents(countries, 0.5), {"S": {"vaccine": {"passes": True, "on": [["B", 0.9], ["A", 0.5]], "of": 3}}})
        self.assertNotIn("dependents", build.summary({"dependents": {}, "overview": {}, "profile": {}}))
        self.assertNotIn("reliance", build.SHARED_KEYS)

    def test_conclusion_keeps_its_order_and_says_when_it_cannot_conclude(self):
        tax, years = common.taxonomy(), list(range(2016, 2026))
        none = {"text": "This site holds too little evidence to describe it. That is a gap here, not a finding about the country.", "sources": []}
        self.assertEqual(insight.conclusion({"coverage": []}, {}, None, tax, years, {}), [none])
        official = {"tier": "T1", "evidence": [{"source_id": "ema_sites"}]}
        flow = lambda v, **more: {"years": {"2024": {"value": v}}} | more  # noqa: E731
        c = {"coverage": ["research"], "cells": {"modality/sm_api/commercial_ds": official, "modality/vaccine/commercial_ds": official},
             "trends": {"started": [100] * 7 + [90] * 3, "home": [60] * 7 + [20] * 3},
             "trade": {"all": {"imports": flow(10000), "exports": flow(1000)}, "vaccine": {"imports": flow(5000)}, "cell": {"imports": flow(100)}},
             "reliance": {"vaccine": {"supplier": "NLD", "share": 0.6, "passes": True}, "cell": {"supplier": "USA", "share": 0.9, "passes": False}}}
        many = ["sm_api", "peptide", "vaccine", "adc", "plasma"]
        long = {"cells": {f"modality/{m}/commercial_ds": official for m in many}}
        fewer = {"cells": {f"modality/{m}/commercial_ds": official for m in many[:3]}}
        usual = insight.official({"A": long, "B": fewer}, tax)
        self.assertEqual(usual["commercial_ds"]["vaccine"], 2)
        self.assertEqual(insight.makes(long, tax, usual)[0], "Official records show commercial drug substance for 5 modalities. Of these, the fewest countries have such a record for antibody-drug conjugates, plasma-derived products and peptides.")
        answers = {q: {"support": "thin" if q == "treatment" else "well" if q == "research" else "partly"} for q in tax["profile_headings"]}
        got = [x["text"] for x in insight.conclusion(c, answers, {"years": ["2024"]}, tax, years, {"NLD": "Netherlands"})]
        self.assertEqual(got, [
            "Official records show commercial drug substance for vaccines (conventional) and small-molecule API.",
            "Trials run only here fell 67% between 2016 to 2018 and 2023 to 2025, while trials shared with other countries rose 75%.",
            "Pharma imports were 10 times exports by value in 2024. The Netherlands supplied 60% of its imports of human vaccines, though it may pass on goods made elsewhere.",
            "How far to trust this: well supported on clinical research; thin on treatment evidence."])

    def test_income_groups_add_a_second_comparison(self):
        self.assertEqual([income.in_force(date(2027, 1, 1)), income.in_force(date(2027, 7, 1))], ["2026-07-01", "2027-07-01"])
        record = lambda k, level: {"id": k, "incomeLevel": {"id": level}}  # noqa: E731
        self.assertEqual(income.groups([record("KOR", "HIC"), record("EAS", "NA"), record("XXX", "LIC")], {"KOR"}), {"KOR": {"group": "high-income"}})
        typ = {"high-income": {"per_million": {"value": 62.9, "countries": 40}, "industry": {"value": 0.8, "countries": 40}}}
        self.assertEqual(insight.income_peers({"income": {"group": "high-income"}}, typ)[0], "Among 40 high-income countries, the typical one has 62.9 open trials per million people, with 80% led by industry.")
        self.assertIsNone(insight.income_peers({}, typ))

    def test_modality_analysis_counts_once_and_keeps_stages_apart(self):
        rules = common.matcher(common.taxonomy()["modalities"])
        world, local = trends.by_modality([study(["Egypt", "Kenya"], "trastuzumab deruxtecan"), study(["Egypt"], "BNT162 mRNA"), study(["Atlantis"], "mRNA")], common.country_lookup(), rules)
        self.assertEqual((world["all"], world["adc"], world["home/adc"], world["mrna"], world["home/mrna"]), (2, 1, 0, 1, 1))  # a trial with no placed site is not counted
        self.assertEqual(local["adc"], {"EGY": 1, "KEN": 1})
        self.assertEqual(trends.ends([local] * 10, "KEN")["adc"], [3, 3])
        cell = lambda tier, source: {"tier": tier, "evidence": [{"source_id": source}]}  # noqa: E731
        made = lambda name, **axes: {"name": name, "cells": {f"modality/adc/{a}": x for a, x in axes.items()}}  # noqa: E731
        countries = {"AAA": made("United Kingdom", commercial_ds=cell("T1", "ema_sites"), commercial_dp=cell("T3", "x")), "BBB": made("Japan", clinical_ds=cell("T3", "y")), "CCC": {"name": "Chad"}}
        for k in ("AAA", "BBB"):
            countries[k]["reliance"] = {"immuno": {"supplier": "CCC", "share": 0.6 if k == "AAA" else 0.2, "passes": False}}
        lines, counts = modalities.made("adc", common.taxonomy(), countries)
        self.assertEqual(counts, {"ds": 2, "dp": 1})
        self.assertEqual([t for t, _ in lines], ["Drug substance has a record in 2 countries and drug product in 1 country; 1 has both.", "Official records show commercial drug substance in 1 country: the United Kingdom."])
        said = modalities.supplied("adc", {"years": ["2024"]}, common.taxonomy(), countries)[0][0]
        found = modalities.analyse(countries, None, {"years": ["2024"]}, common.taxonomy())
        self.assertEqual(set(found["suppliers"]["immuno"].values()), {"CCC"})
        self.assertEqual((found["items"]["adc"]["group"], "group" in found["items"]["gene"]), ("immuno", False))
        self.assertIn("Chad is the largest supplier to 2 of 2 importing countries in 2024. In 1 of the 2, one supplier provides at least half", said)
        self.assertEqual(modalities.supplied("gene", {"years": ["2024"]}, common.taxonomy(), countries), [])

    def test_the_fastest_riser_is_set_beside_the_world(self):
        rules, world = self.RULES | {"standout_trials": 10}, {"adc": [10] * 7 + [40] * 3, "mrna": [10] * 10}
        c = {"trends": {"modality": {"adc": [19, 92], "mrna": [1, 60]}}}  # one early trial is too few to call a rise
        self.assertEqual(insight.riser(c, world, common.taxonomy(), rules)[0], "By modality, trials rose most in antibody-drug conjugates, from 19 to 92 (4.8 times as many; worldwide 4.0 times as many).")
        self.assertIsNone(insight.riser({"trends": {}}, world, common.taxonomy(), rules))

    def test_a_published_reason_shows_only_while_its_change_does(self):
        row = {"iso3": "JPN", "trials": "only here", "direction": "fall", "source_id": "s", "record_url": "https://x", "record_date": "2021-10-22", "summary": "Why."}
        found = reasons.by_country([row], {"JPN"}, {"s": {"status": "live"}})["JPN"]
        falling = {"trends": {"started": [100] * 7 + [90] * 3, "home": [60] * 7 + [20] * 3}, "reasons": found}
        level = {"trends": {"started": [100] * 10, "home": [60] * 10}, "reasons": found}
        self.assertEqual([len(insight.reasons(c, self.RULES)) for c in (falling, level, falling | {"reasons": [found[0] | {"direction": "rise"}]}, {})], [1, 0, 0, 0])
        for change in ({"source_id": "other"}, {"trials": "some"}, {"direction": "up"}, {"record_url": "http://x"}, {"record_date": "2021"}, {"summary": ""}, {"iso3": "ZZZ"}):
            with self.assertRaises(SystemExit):
                reasons.by_country([row | change], {"JPN"}, {"s": {"status": "live"}})

    def test_home_and_shared_trials_are_compared_apart(self):
        c = {"trends": {"started": [100] * 7 + [90] * 3, "home": [60] * 7 + [20] * 3}}
        self.assertEqual(insight.split(c, self.RULES), [("only here", 180, 60, "\u221267%"), ("shared", 120, 210, "+75%")])
        self.assertIn("Sites only here: \u221267%. Shared with other countries: +75%.", insight.direction(c, None, self.RULES, list(range(2016, 2026)))["note"])
        few = {"trends": {"started": [100] * 10, "home": [1] * 10}}
        self.assertEqual([p[3] for p in insight.split(few, self.RULES)], ["too few to compare", "no clear change"])
        self.assertEqual(insight.split({"trends": {"started": [100] * 10}}, self.RULES), [])  # an older snapshot without the split

    def test_change_needs_enough_trials(self):
        years, typ = list(range(2016, 2026)), {"": {"trend": {"value": 1.15, "countries": 9}}}
        line = lambda s: insight.trend_line({"trends": {"started": s}}, typ, years, self.RULES)[0][0]  # noqa: E731
        self.assertIn("50% fewer started from 2023 to 2025 than from 2016 to 2018", line([10] * 7 + [5] * 3))
        self.assertIn("3.0 times as many started from 2023 to 2025 as", line([10] * 7 + [30] * 3))
        self.assertIn("About as many started", line([10] * 10))
        self.assertIn("A trend needs", line([1] * 10))
        self.assertEqual(insight.trend_line({}, typ, years, self.RULES), [])


class Highlights(unittest.TestCase):
    def test_each_finding_follows_its_rule(self):
        tax = {"profile_rules": {"standout_trials": 10, "highlight_starts": 500}, "modalities": {"a": {"label": "Vaccine"}, "b": {"label": "Peptide"}}}
        start = lambda first, last: {"started": [first, 0, 0, 0, 0, 0, 0, 0, 0, last]}  # noqa: E731
        countries = {
            "UPP": {"name": "Up", "regulatory": [{}], "trends": start(500, 1500), "coverage": [1, 2, 3, 4]},
            "DWN": {"name": "Down", "regulatory": [], "trends": start(1000, 500)},
            "SML": {"name": "Small", "regulatory": [], "trends": start(499, 4990)},  # moved most, but too few starts
        }
        trend, more, listed = insight.highlights(countries, {"trend": 1.15}, tax, list(range(2016, 2026)), [{"theme": "Supply"}])
        self.assertEqual(trend["text"], "3.0 times as many trials started in Up from 2023 to 2025 as from 2016 to 2018. In Down, 50% fewer did.")
        self.assertIn("among the 2 countries", trend["basis"])
        self.assertEqual(more["theme"], "Supply")
        self.assertTrue(listed["text"].startswith("1 of 3 "))

    def test_modality_and_supply_findings_follow_their_rules(self):
        tax = {"profile_rules": {"highlight_modality_starts": 100, "highlight_importers": 2}, "modalities": {"a": {"label": "Peptides"}, "b": {"label": "Vaccines"}}, "trade_groups": {"all": {"label": "All"}, "x": {"label": "Antibiotics in bulk"}}}
        found = {"years": list(range(2016, 2026)), "world": {"all": [300] * 10, "a": [50] * 7 + [200] * 3, "b": [30] * 7 + [300] * 3},  # b rose more, from too few
                 "countries": {"UPP": {"modality": {"a": [15, 300]}}, "DWN": {"modality": {"a": [60, 60]}}}}
        relies = lambda s: {"reliance": {g: {"supplier": s} for g in ("all", "x")}}  # noqa: E731
        countries = {"UPP": {"name": "Up"} | relies("DWN"), "DWN": {"name": "Down"}, "SML": {"name": "Small"} | relies("DWN")}
        rise, supply = modalities.findings(found, {"years": ["2024"]}, countries, tax)
        self.assertEqual(rise["text"], "4.0 times as many trials of peptides started from 2023 to 2025 as from 2016 to 2018. Up had a site in 50% of them, against 10% before.")
        self.assertEqual(supply["text"], "Down is the largest supplier of antibiotics in bulk to 2 of the 2 countries that import them in quantity.")
        self.assertEqual(rise["turn"], {"layer": "research/modality/a", "at": ["UPP"]})
        self.assertEqual(supply["link"], "country=DWN&layer=trade/x/exports")
        self.assertEqual(modalities.findings(None, None, countries, tax), [])

    def test_testing_and_making_finding_takes_the_widest_gap(self):
        tax = {"profile_rules": {"standout_trials": 10, "highlight_modality_starts": 100}, "modalities": {"a": {"label": "Peptides", "match": ["x"]}, "b": {"label": "Vaccines", "match": ["y"]}, "c": {"label": "Fill"}}, "trade_groups": {}}
        c = lambda a, b, *made: {"activity": {"modality/a": {"trials": a}, "modality/b": {"trials": b}}, "cells": {f"modality/{k}": {"evidence": [{}] if k != "b/clinical_ds" else []} for k in made}}  # noqa: E731
        countries = {"X": c(10, 10, "a/clinical_ds"), "Y": c(50, 9, "a/commercial_dp", "b/clinical_ds"), "Z": c(12, 10)}
        (gap,) = modalities.findings(None, None, countries, tax)  # a: 3 tested, 2 made. b: 2 tested, none made, as an empty cell is not a record
        self.assertEqual(gap["text"], "2 countries have at least 10 open trials of vaccines. Records show making in none.")
        self.assertEqual(gap["turn"], {"layer": "both/b", "at": []})
        self.assertIn("among the 2 modalities", gap["basis"])
        self.assertEqual(modalities.findings(None, None, {"Y": countries["Y"] | {"activity": {}}}, tax), [])

    def test_no_trend_finding_without_both_directions(self):
        tax = {"profile_rules": {"standout_trials": 10, "highlight_starts": 1}, "modalities": {"a": {"label": "Vaccine"}}}
        found = insight.highlights({"UPP": {"name": "Up", "regulatory": [], "trends": {"started": [1] * 9 + [9]}}}, {"trend": 1}, tax, list(range(2016, 2026)))
        self.assertEqual([h["theme"] for h in found], ["Regulators"])


class Population(unittest.TestCase):
    def test_regions_are_dropped(self):
        rec = lambda iso3, n: {"countryiso3code": iso3, "value": n, "date": "2025"}  # noqa: E731
        self.assertEqual(population.latest([rec("AFE", 9), rec("GBR", 5), rec("FRA", None)], {"GBR", "FRA"}), {"GBR": {"value": 5, "year": 2025}})

    def test_rate(self):
        c = country(50, population={"value": 25_000_000, "year": 2025})
        self.assertEqual(insight.per_million(c), 2)
        self.assertIsNone(insight.per_million(country(50)))
        self.assertEqual(insight.average({"A": c, "B": country(50)})["per_million"], 2)  # B has no population, so it is left out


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
        snap = {n: json.loads((common.REFRESHED / f"{n}.json").read_text(encoding="utf-8")) for n in ("who_pq", "who_ncd", "who_stats", "fda_labels", "ema_sites")}
        surveyed = {r["iso3"] for r in build.who_ncd_evidence(snap["who_ncd"])}
        self.assertEqual({k for k, c in atlas["countries"].items() if c.get("cells")}, curated | set(ema.EEA) | set(snap["who_pq"]["countries"]) | set(snap["fda_labels"]["countries"]) | set(snap["ema_sites"]["countries"]) | set(snap["who_stats"]["countries"]) | surveyed)


class Coverage(unittest.TestCase):
    def test_each_theme_needs_its_own_data(self):
        cell = {"evidence": [{}]}
        self.assertEqual(build.coverage({"regulatory": []}, 20, 20), [])
        self.assertEqual(build.coverage({"regulatory": [], "trials": {"total": 19}}, 20, 20), [])
        self.assertEqual(build.coverage({"regulatory": [{}], "trials": {"total": 20}}, 20, 20), ["regulator", "research"])
        self.assertEqual(build.coverage({"regulatory": [], "decrs": {"sites": 1}}, 20, 20), ["manufacturing"])
        self.assertEqual(build.coverage({"regulatory": [], "cells": {"treatment/haem_onc/approved": cell}}, 20, 20), ["treatment"])

    def test_a_fruitless_search_is_not_coverage(self):
        self.assertEqual(build.coverage({"regulatory": [], "cells": {"modality/vaccine/commercial_dp": {"evidence": []}}}, 20, 20), [])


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
        self.assertTrue(all(v.get("shared") for k, v in cells["LUX"]["cells"].items() if k.endswith("/approved")))
        self.assertFalse(any(v.get("shared") for k, v in cells["LUX"]["cells"].items() if not k.endswith("/approved")))
        self.assertFalse(any(c.get("shared") for c in cells["EGY"]["cells"].values()))


class FdaApprovals(unittest.TestCase):
    @staticmethod
    def app(number, *ingredients, status="Prescription", brand="BRAND", on="20200101"):
        return {"application_number": number, "submissions": [{"submission_type": "ORIG", "submission_status": "AP", "submission_status_date": on}],
                "products": [{"marketing_status": status, "brand_name": brand, "active_ingredients": [{"name": i} for i in ingredients]}]}

    @staticmethod
    def label(number, text, brand="BRAND"):
        return {"openfda": {"application_number": [number], "brand_name": [brand]}, "indications_and_usage": [text]}

    def test_counts_each_ingredient_once_and_only_if_marketed(self):
        got = fda_approvals.tally(
            [self.app("BLA1", "ADALIMUMAB"), self.app("BLA2", "ADALIMUMAB-ADBM"), self.app("NDA3", "OLD", status="Discontinued"), self.app("NDA4", "NEW", on="20260101", brand="NEWBRAND")],
            [self.label("BLA1", "Treatment of plaque psoriasis."), self.label("NDA3", "Treatment of asthma."), self.label("NDA4", "Treatment of psoriasis.")])
        self.assertEqual((got["total"], got["area"], got["biologics_centre"]), (2, {"immuno": 2}, 0))
        self.assertEqual(got["examples"]["immuno"][0], {"name": "Newbrand", "application": "NDA4"})

    def test_biologics_centre_licences_come_from_labels(self):
        got = fda_approvals.tally([self.app("NDA1", "X")], [self.label("BLA9", "Treatment of hemophilia B.")])
        self.assertEqual((got["total"], got["biologics_centre"], got["with_indication"], got["area"]), (2, 1, 1, {"rare": 1}))

    def test_ignores_text_that_is_not_an_indication(self):
        areas = matcher(taxonomy()["areas"])
        def tags(text, brand="BRAND"):
            said = fda_approvals.indications(self.label("NDA1", text, brand))
            return {k for k, rx in areas.items() if rx.search(said)}
        self.assertEqual(tags("BRAND is indicated for asthma. Limitations of Use: not for diabetes. 1.2 Psoriasis BRAND is indicated for psoriasis."), {"resp", "immuno"})
        self.assertEqual(tags("Treatment of hypertension. Control should be part of comprehensive cardiovascular risk management, including diabetes management and smoking cessation."), {"cardio"})
        self.assertEqual(tags("Anaplastic lymphoma kinase (ALK)-positive non-small cell lung cancer."), {"solid_onc"})
        self.assertEqual(tags("PANRETIN is indicated for Kaposi's sarcoma.", "Panretin"), {"solid_onc"})
        self.assertEqual(tags("Prevention of pregnancy."), set())

    def test_fills_the_approved_axis_for_the_us_only_and_says_what_is_missing(self):
        snap = {"source_id": "openfda_approvals", "data_as_of": "2026-12-29", "countries": {"USA": {"area": {"immuno": 2}, "examples": {"immuno": [{"name": "A", "application": "NDA4"}]}}}}
        (row,) = build.fda_approval_evidence(snap)
        self.assertEqual((row["iso3"], row["item"], row["axis"], row["evidence_class"]), ("USA", "immuno", "approved", "official"))
        self.assertIn("Vaccines are on a separate FDA list", row["summary"])
        self.assertIn("NDA4", row["record_url"])
        cells = {k: v for k, v in build.build(TODAY)["countries"]["USA"]["cells"].items() if k.endswith("/approved")}
        self.assertEqual(len(cells), len(taxonomy()["areas"]))
        self.assertFalse(any(v.get("shared") for v in cells.values()))


class FdaBiologics(unittest.TestCase):
    PAGE = ('<html><p>Content current as of:</p><time datetime="2026-12-22T00:00:00Z">12/22/2026</time><table><tr><th>Product Name</th><th>Maker</th></tr>'
            '<tr><td><a href="/x/kym">KYMRIAH&nbsp;(tisagenlecleucel)</a></td><td>N</td></tr><tr><td>HPC, Cord Blood - Bank</td><td>B</td></tr></table></html>')

    def test_reads_the_list_and_its_own_date(self):
        self.assertEqual(fda_biologics.listing(self.PAGE, "Product Name"), ("2026-12-22", [
            {"name": "KYMRIAH (tisagenlecleucel)", "link": "/x/kym"}, {"name": "HPC, Cord Blood - Bank", "link": ""}]))
        with self.assertRaises(SystemExit):
            fda_biologics.listing(self.PAGE.replace("Product Name", "Something else"), "Product Name")

    def test_names_and_uses(self):
        self.assertEqual([fda_biologics.brand(n) for n in ("KYMRIAH (tisagenlecleucel)", "OTARMENI™ (x)", "Ducord, HPC Cord Blood", "HPC, Cord Blood - Bank")], ["KYMRIAH", "OTARMENI", "Ducord", ""])
        self.assertEqual(fda_biologics.page_use("<p>Manufacturer: N</p><h2>Indication</h2><p>Treatment of leukemia.</p><h2>Product Information</h2><p>asthma</p>"), "Treatment of leukemia.")

    def test_a_page_is_read_once(self):
        kept = {"from": "page", "use": "Treatment of leukemia."}
        with mock.patch.object(fda_biologics, "ask", return_value={"results": []}), mock.patch.object(fda_biologics, "get_text") as page:
            self.assertEqual(fda_biologics.look_up({"name": "KYMRIAH (x)", "link": "/x"}, kept), kept)
            page.assert_not_called()

    def test_each_list_gives_its_own_records(self):
        counts, _ = fda_biologics.therapies([{"name": "KYMRIAH (x)"}, {"name": "LAVIV (y)"}], {}, lambda p, kept: {"from": "page", "use": "leukemia" if "KYM" in p["name"] else "wrinkles"})
        self.assertEqual((counts["total"], counts["placed"], counts["area"], counts["examples"]), (2, 1, {"haem_onc": 1}, {"haem_onc": ["KYMRIAH"]}))
        dress = "herpes-simplex virus type 1 (HSV-1) vector-based gene therapy for dystrophic epidermolysis bullosa"
        self.assertEqual(fda_biologics.therapies([{"name": "V"}], {}, lambda p, kept: {"from": "label", "use": dress})[0]["area"], {"rare": 1})
        got = build.fda_biologic_evidence({"source_id": "fda_vaccines", "data_as_of": "2026-11-23", "countries": {"USA": {"total": 94}}},
                                          {"source_id": "fda_cgt", "data_as_of": "2026-12-22", "countries": {"USA": counts}})
        self.assertEqual([(r["item"], r["axis"], r["source_id"]) for r in got], [("infect", "approved", "fda_vaccines"), ("haem_onc", "approved", "fda_cgt")])
        self.assertEqual(build.fda_biologic_evidence(None, None), [])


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


class OpenAlex(unittest.TestCase):
    def test_window_is_whole_months(self):
        self.assertEqual(openalex.window(date(2026, 12, 31)), ("2024-12-01", "2026-11-30"))
        self.assertEqual(openalex.window(date(2027, 1, 3)), ("2025-01-01", "2026-12-31"))

    def test_counts_by_country(self):
        groups = [{"key_display_name": n, "count": c} for n, c in (("Egypt", 3), ("Unknown", 9))]
        self.assertEqual(openalex.counts(groups, {"egypt": "EGY"}), {"EGY": 3})

    def test_articles_never_touch_a_cell(self):
        for c in build.build(TODAY)["countries"].values():
            for cell in c.get("cells", {}).values():
                self.assertNotIn("openalex", [e["source_id"] for e in cell["evidence"]])


class WhoPrequalification(unittest.TestCase):
    LOOKUP = {"india": "IND", "china": "CHN"}

    def test_table(self):
        page = ('<table><tr><th>INN<!-- x --> <span>Sort descending</span></th><th>Applicant</th></tr>'
                '<tr><td><a href="/prequal/medicines/x">Oxytocin</a></td><td>A &amp; B</td></tr></table>')
        self.assertEqual(list(who_pq.table(page)), [({"INN": "Oxytocin", "Applicant": "A & B"}, "/prequal/medicines/x")])
        self.assertEqual(list(who_pq.table("<p>moved</p>")), [])

    def test_only_the_right_kind_of_site_counts(self):
        site = '<div class="field field--name-field-country-tx field__item">{}</div>'
        page = (site.format("Applicant land") + '<div class="site-details-activity-container"><div>API Manufacturing Site(s)</div>' + site.format("China")
                + '<div class="site-details-activity-container"><div>FPP Manufacturing Site(s)</div>' + site.format("India"))
        self.assertEqual(who_pq.countries_on(page, "api", self.LOOKUP), ["CHN"])
        self.assertEqual(who_pq.countries_on(page, "fpp", self.LOOKUP), ["IND"])

    def test_vaccine_country_falls_back_to_a_national_regulator(self):
        def field(name, value):
            return f'<div class="field field--name-field-vwa-{name} x"><div class="field__item">{value}</div></div>'
        nra = field("nra", "CDSCO") + field("nra-country", "India")
        self.assertEqual(who_pq.countries_on(field("manufacturer-country", "China") + nra, "vaccine", self.LOOKUP), ["CHN"])
        self.assertEqual(who_pq.countries_on(nra, "vaccine", self.LOOKUP), ["IND"])
        ema_led = field("nra", "European Medicines Agency") + field("nra-country", "India")
        self.assertEqual(who_pq.countries_on(ema_led, "vaccine", self.LOOKUP), [])

    def test_items(self):
        fpp = {"Product Type": "Finished Pharmaceutical Product", "INN, Dosage Form and Strength": "Zidovudine", "Dosage Form": "Tablet"}
        self.assertEqual(who_pq.item("fpp", fpp), "sm_dp")
        self.assertEqual(who_pq.item("fpp", fpp | {"Dosage Form": "Solution for injection"}), "fillfinish")
        self.assertIsNone(who_pq.item("fpp", fpp | {"Product Type": "Biotherapeutic Product"}))
        self.assertIsNone(who_pq.item("vaccine", {"Commercial Name": "Comirnaty"}))

    def test_certificates_count_only_while_in_date(self):
        snap = {"source_id": "anvisa_gmp", "data_as_of": "2026-12-31", "certificates": [
            ["A Pharma Ltd", "THA", "sm_api", "commercial_ds", "1", "2027-05-01"], ["A Pharma Limited", "THA", "sm_api", "commercial_ds", "2", "2027-06-01"],
            ["B", "URY", "fillfinish", "commercial_dp", "3", "2027-01-31"]]}
        api, sterile = build.anvisa_evidence(snap, date(2027, 1, 31))
        self.assertEqual((api["iso3"], api["evidence_class"], api["record_date"]), ("THA", "official", "2026-12-31"))
        self.assertIn("1 company has", api["summary"])
        self.assertEqual(sterile["record_date"], "2025-06-30")
        self.assertEqual([r["iso3"] for r in build.anvisa_evidence(snap, date(2027, 2, 1))], ["THA"])

    def test_who_api_sites_fill_only_what_the_api_list_does_not(self):
        page = {"kind": "fpp", "items": {"commercial_ds": "sm_api", "commercial_dp": "sm_dp"}, "product": "X", "sites": [
            ["commercial_ds", "A", "IND"], ["commercial_ds", "B", "THA"], ["commercial_ds", "C (Suspended)", "MYS"], ["commercial_dp", "D", "LVA"]]}
        got = build.who_api_site_evidence({"source_id": "who_pq", "data_as_of": "2026-12-31", "products": {"p": page}}, {"countries": {"IND": {"api/sm_api/commercial_ds": 1}}})
        self.assertEqual([(r["iso3"], r["item"], r["axis"]) for r in got], [("THA", "sm_api", "commercial_ds")])

    def test_vaccine_makers_are_proxies(self):
        rows_ = build.who_pq_evidence({"source_id": "who_pq", "data_as_of": "2026-12-31", "countries": {
            "IND": {"vaccine/vaccine/commercial_dp": 2, "api/sm_api/commercial_ds": 1}}})
        self.assertEqual([r["evidence_class"] for r in rows_], ["proxy", "official"])


class EmaSites(unittest.TestCase):
    TEXT = """
A.   MANUFACTURERS OF THE BIOLOGICAL ACTIVE SUBSTANCE AND MANUFACTURERS RESPONSIBLE FOR BATCH RELEASE

Name and address of the manufacturers of the biological active substance(s)

Maker One
1 Road
Morris Plains, New Jersey 07950, USA

                    33
Maker Two
4332 Stein
Switzerland.

Name and address of the manufacturers responsible for batch release

Maker Three
90443 Nuremberg
Germany
"""

    def test_only_active_substance_makers_count(self):
        lookup = common.country_lookup() | ema_sites.SPELLINGS
        self.assertEqual(ema_sites.countries_in(self.TEXT, lookup), ({"USA", "CHE"}, 0))
        self.assertEqual(ema_sites.countries_in(self.TEXT.replace("Switzerland.", "Atlantis"), lookup), ({"USA"}, 1))

    def test_country_at_end(self):
        lookup = common.country_lookup() | ema_sites.SPELLINGS
        for line, want in (("Singapore 637022", "SGP"), ("1300 Wavre Belgium", "BEL"), ("Incheon, South Korea 21987", "KOR"), ("Korea, Republic of", "KOR"),
                           ("Taiwan (R.O.C.)", "TWN"), ("Fremont, California 94555 U.S.", "USA"), ("Athens, Georgia", None), ("New Jersey 07950", None), ("Lonza Biologics", None)):
            self.assertEqual(ema_sites.country_at_end(line, lookup), want, line)

    def test_puerto_rico_is_not_also_the_us(self):
        text = self.TEXT.replace("Morris Plains, New Jersey 07950, USA", "Barceloneta\nPuerto Rico 00617\nUSA")
        self.assertEqual(ema_sites.countries_in(text, common.country_lookup() | ema_sites.SPELLINGS), ({"PRI", "CHE"}, 0))

    def test_modalities(self):
        for name, atc, want in (
                ("eptinezumab", "N02CD05", []), ("tisagenlecleucel", "L01XL04", ["cell_auto"]), ("tabelecleucel", "L01XL09", ["cell_allo"]),
                ("onasemnogene abeparvovec", "M09AX09", ["vector", "gene"]), ("COVID-19 mRNA vaccine", "J07BN01", ["mrna"]),
                ("trastuzumab deruxtecan", "L01FD04", ["adc"]), ("nirsevimab", "J06BD08", ["mab_mamm"]), ("ranibizumab", "S01LA04", ["protein_micro"]),
                ("human normal immunoglobulin", "J06BA02", ["plasma"]), ("baclofen", "M03BX01", [])):
            self.assertEqual(ema_sites.modalities(name, atc), want, name)

    def test_official_drug_substance_only(self):
        (row,) = build.ema_site_evidence({"source_id": "ema_sites", "data_as_of": "2026-12-31", "countries": {"CHE": {"adc": 1}}})
        self.assertEqual((row["evidence_class"], row["axis"]), ("official", "commercial_ds"))


class FdaLabels(unittest.TestCase):
    def test_classify(self):
        injected = {"denosumab-adet", "cisplatin", "docetaxel", "tisotumab vedotin"}
        everything = injected | {"baclofen", "riluzole", "albumin human", "interferon beta-1b", "omidubicel-onlv"}
        got = fda_labels.classify("commercial_dp", everything, injected, {"albumin human"})
        self.assertEqual({k: len(v) for k, v in got.items()},
                         {"mab_mamm": 1, "adc": 1, "plasma": 1, "cell_allo": 1, "fillfinish": 4, "sm_dp": 2})
        got = fda_labels.classify("commercial_ds", everything, injected, set())
        self.assertEqual(got["sm_api"], {"cisplatin", "docetaxel", "baclofen", "riluzole"})
        self.assertNotIn("fillfinish", got)

    def test_one_stray_phrase_is_not_enough_for_a_broad_group(self):
        self.assertEqual(fda_labels.classify("commercial_dp", {"baclofen"}, set(), set()), {})

    def test_search_terms(self):
        self.assertEqual(fda_labels.since(date(2026, 12, 31)), "20241201")
        self.assertEqual(fda_labels.plain("Türkiye"), "turkiye")
        self.assertIn('NOT ("bags made in"', fda_labels.search(["x"], ["made in"], "20241201"))
        self.assertEqual(fda_labels.naming(["Avelumab"]), 'openfda.generic_name:("avelumab")')
        self.assertIn('"product of ireland"', fda_labels.search(fda_labels.spellings("IRL"), ["product of"], "20241201"))

    def test_labels_are_proxies_and_never_touch_treatment(self):
        (row,) = build.fda_label_evidence({"source_id": "openfda_labels", "data_as_of": "2026-12-31", "from": "20241201", "countries": {
            "IRL": {"mab_mamm/commercial_ds": {"medicines": 1, "examples": ["donanemab-azbt"]}}}})
        self.assertEqual((row["evidence_class"], row["dimension"], row["axis"]), ("proxy", "modality", "commercial_ds"))
        self.assertIn("origin of 1 medicine in", row["summary"])


class UsLabelMakers(unittest.TestCase):
    @staticmethod
    def records(**makes):
        return build.us_label_evidence({"source_id": "dailymed", "data_as_of": "2026-12-31", "countries": {"IRL": {"Secret Name": {k.replace("__", "/"): v for k, v in makes.items()}}}})

    def test_one_proxy_per_cell_without_company_names(self):
        (row,) = self.records(mab_mamm__commercial_dp={"dupilumab": "a", "sarilumab": "b", "alirocumab": "c", "nirsevimab": "d"})
        self.assertEqual((row["evidence_class"], row["item"], row["axis"]), ("proxy", "mab_mamm", "commercial_dp"))
        self.assertIn("4 medicines", row["summary"])
        self.assertTrue(row["record_url"].endswith("setid=a"), "the link opens the label the summary names")
        self.assertNotIn("Secret", json.dumps(row))

    def test_leaves_out_makers_of_another_step_or_a_diluent(self):
        self.assertEqual(self.records(radio__commercial_ds={"piflufolastat f-18": "a"}, adc__commercial_ds={"tisotumab vedotin": "a"}, fillfinish__commercial_dp={"water": "a"},
                                      plasma__commercial_ds={"coagulation factor ix (recombinant)": "a"}, vector__commercial_dp={"voretigene neparvovec-rzyl": "a"}), [])

    def test_two_readings_of_us_labels_do_not_agree_with_each_other(self):
        shelf = taxonomy()["shelf_life_months"]
        self.assertEqual(build.score([ev("proxy", "dailymed"), ev("proxy", "openfda_labels")], False, TODAY, shelf)["tier"], "T3")
        self.assertEqual(build.score([ev("proxy", "dailymed"), ev("proxy", "sec_edgar")], False, TODAY, shelf)["tier"], "T2")


class WhoNcdSurvey(unittest.TestCase):
    def test_latest_round_only_and_unclear_answers_dropped(self):
        rec = lambda iso3, value, year=2021: {"SpatialDim": iso3, "Value": value, "TimeDim": year}  # noqa: E731
        answers = {code: [] for codes in who_ncd.CELLS.values() for code in codes}
        answers["dialysis"] = [rec("KEN", "No"), rec("KEN", "Yes", 2019), rec("PER", "Don't know"), rec("AFR", "Yes")]
        answers["renaltrans"] = [rec("KEN", "Yes")]
        self.assertEqual(who_ncd.tally(answers, {"KEN", "PER"}),
                         (2021, {"KEN": {"renal/deliverable": {"yes": ["kidney transplantation"], "no": ["dialysis"]}}}))

    def test_a_no_never_creates_a_cell(self):
        rows_ = build.who_ncd_evidence({"source_id": "who_ncd", "data_as_of": "2021", "countries": {"KEN": {
            "renal/deliverable": {"yes": ["dialysis"], "no": ["kidney transplantation"]},
            "ophth/deliverable": {"yes": [], "no": ["retinal photocoagulation"]}}}})
        self.assertEqual([(r["item"], r["evidence_class"], r["record_date"]) for r in rows_], [("renal", "proxy", "2021-12-31")])
        self.assertIn("not generally available: kidney transplantation", rows_[0]["summary"])


class WhoStats(unittest.TestCase):
    @staticmethod
    def rec(iso3, year, value, nature=None, note=None):
        return {"SpatialDim": iso3, "TimeDim": year, "NumericValue": value, "Dim1": nature, "Comments": note}

    def test_latest_figure_decides_and_a_zero_makes_no_record(self):
        r = self.rec
        got = who_stats.tally({"TB_c_mdr_tx": [r("KEN", 2024, 5), r("KEN", 2025, 7), r("PER", 2024, 9), r("PER", 2025, 0), r("FRA", 2020, 3), r("AFR", 2025, 8), r("GBR", 2025, None)]},
                              {"KEN", "PER", "FRA", "GBR"}, 2026)
        self.assertEqual(got, {"KEN": {"TB_c_mdr_tx": {"value": 7, "year": 2025}}})

    def test_modelled_and_third_party_figures_are_left_out(self):
        r = self.rec
        got = who_stats.tally({"HEPATITIS_HBV_TREATMENT_NUM": [r("KEN", 2025, 7, "DATANATURE_MODELLED"), r("FRA", 2025, 4, "DATANATURE_COUNTRYREPORTED", "Source: ECDC 2025"),
                                                              r("PER", 2025, 3, "DATANATURE_COUNTRYREPORTED")]}, {"KEN", "PER", "FRA"}, 2026)
        self.assertEqual(set(got), {"PER"})

    def test_several_figures_from_who_stay_a_signal(self):
        figures = {"WHS4_100": {"value": 94.4, "year": 2025}, "WHS8_110": {"value": 90, "year": 2025}, "TB_c_mdr_tx": {"value": 1200, "year": 2025}}
        found = build.who_stats_evidence({"source_id": "who_stats", "countries": {"KEN": figures}})
        self.assertEqual({(r["item"], r["axis"], r["evidence_class"], r["record_date"]) for r in found}, {("infect", "deliverable", "proxy", "2025-12-31")})
        self.assertIn("94.4%", found[0]["summary"])  # never rounded up to a full 100%
        self.assertIn("1,200", found[2]["summary"])
        self.assertEqual(build.score(found, False, TODAY, taxonomy()["shelf_life_months"])["tier"], "T3")


class Eurostat(unittest.TestCase):
    @staticmethod
    def cube(geos, years, values, units=("NR",)):
        dims = {"unit": units, "geo": geos, "time": years}
        return {"id": list(dims), "size": [len(v) for v in dims.values()], "value": values,
                "dimension": {k: {"category": {"index": {c: n for n, c in enumerate(v)}}} for k, v in dims.items()}}

    def test_reads_the_flat_list_and_keeps_the_latest_figure(self):
        cube = self.cube(["DE", "EL", "EU27_2020", "ZZ"], ["2023", "2024"], {"0": 5, "1": 6, "2": 7, "4": 99, "5": 99, "7": 1})
        got, strange = eurostat.tally({"hlth_co_ces": cube}, {"DEU", "GRC"})
        self.assertEqual(got, {"DEU": {"hlth_co_ces": {"value": 6, "year": 2024}}, "GRC": {"hlth_co_ces": {"value": 7, "year": 2023}}})
        self.assertEqual(strange, {"ZZ"})

    def test_refuses_an_answer_that_mixes_units(self):
        with self.assertRaises(SystemExit):
            list(eurostat.cells(self.cube(["DE"], ["2024"], {"0": 1}, units=("NR", "P_HTHAB"))))

    def test_records_are_proxies_for_delivery(self):
        found = build.eurostat_evidence({"source_id": "eurostat", "countries": {"GRC": {"hlth_co_proc3/CM131-138": {"value": 1234, "year": 2024}, "hlth_co_ces": {"value": 9, "year": 2024}}}})
        self.assertEqual([(r["item"], r["axis"], r["evidence_class"], r["record_date"]) for r in found],
                         [("ophth", "deliverable", "proxy", "2024-12-31"), ("maternal", "deliverable", "proxy", "2024-12-31")])
        self.assertIn("1,234", found[0]["summary"])
        self.assertIn("geo=EL", found[0]["record_url"])


class Oecd(unittest.TestCase):
    @staticmethod
    def row(place, code, year, value, mode="_T", unit="PRC", status=""):
        return {"REF_AREA": place, "MEDICAL_PROCEDURE": code, "TIME_PERIOD": year, "OBS_VALUE": value, "MODE_PROVISION": mode, "UNIT_MEASURE": unit, "OBS_STATUS": status}

    def test_latest_total_wins_and_inpatients_fill_in(self):
        table = [self.row("GBR", "CM361", "2023", "5"), self.row("GBR", "CM361", "2024", "4", "HBEDT", "CS"), self.row("GBR", "CM361", "2024", "6"),
                 self.row("USA", "CM361", "2024", "7", "HBEDT", "CS"), self.row("CHL", "CM361", "2024", "0"), self.row("OECD", "CM361", "2024", "9")]
        for order in (table, table[::-1]):
            got, strange = oecd.tally("operations", order, {"GBR", "USA", "CHL"})
            self.assertEqual(got, {"GBR": {"CM361": {"value": 6, "year": 2024}}, "USA": {"CM361": {"value": 7, "year": 2024, "inpatients": True}}})
            self.assertEqual(strange, {"OECD"})

    def test_figures_in_thousands_are_refused(self):
        with self.assertRaises(SystemExit):
            oecd.tally("operations", [self.row("GBR", "CM361", "2024", "5") | {"UNIT_MULT": "3"}], {"GBR"})

    def test_records_and_the_overlap_with_eurostat(self):
        figures = {"medicines": {"A10": {"value": 104.6, "year": 2024, "differs": True}}, "operations": {"CM361": {"value": 13764, "year": 2024, "inpatients": True}}}
        found = build.oecd_evidence({"source_id": "oecd_health", "countries": {"GBR": figures, "DEU": figures}}, {"DEU"})
        self.assertEqual([(r["iso3"], r["item"], r["axis"], r["evidence_class"], r["record_date"]) for r in found],
                         [("GBR", "metabolic", "available", "proxy", "2024-12-31"), ("GBR", "cardio", "deliverable", "proxy", "2024-12-31"), ("DEU", "metabolic", "available", "proxy", "2024-12-31")])
        self.assertIn("104.6 daily doses", found[0]["summary"])
        self.assertIn("counts them differently", found[0]["summary"])
        self.assertIn("13,764, hospital inpatients only", found[1]["summary"])


class Uhc(unittest.TestCase):
    def test_latest_year_wins_and_regions_are_dropped(self):
        recs = [{"SpatialDim": "GBR", "TimeDim": y, "NumericValue": v} for y, v in ((2021, 80.4), (2019, 70.0))]
        recs.append({"SpatialDim": "EUR", "TimeDim": 2021, "NumericValue": 79})
        self.assertEqual(who_uhc.latest(recs, {"GBR"}), {"GBR": {"value": 80, "year": 2021}})


class Trade(unittest.TestCase):
    GROUPS = {"all": {"codes": ["30"]}, "vaccine": {"codes": ["300241"]}, "antibiotic": {"codes": ["2941"]}}
    CODES = {"56": "BEL", "58": "BEL", "826": "GBR", "490": "S19"}

    def tally(self, *flows):
        return trade.tally(flows, self.GROUPS, self.CODES, {"BEL", "GBR"})

    def test_each_flow_counts_once_each_way_and_in_every_group_it_fits(self):
        out, years = self.tally(["2023", "56", "826", "300241", "50", "1"], ["2024", "56", "826", "300241", "100", "2"],
                                ["2024", "58", "826", "300490", "300", "5"], ["2024", "826", "56", "294110", "7", "1"])
        self.assertEqual(years, ["2023", "2024"])
        self.assertEqual(out["BEL"]["all"]["exports"]["years"]["2024"], {"value": 400, "tonnes": 7}, "both Belgian codes are one country")
        self.assertEqual(out["GBR"]["vaccine"]["imports"]["years"], {"2023": {"value": 50, "tonnes": 1}, "2024": {"value": 100, "tonnes": 2}})
        self.assertEqual(out["GBR"]["all"]["imports"]["partners"], [{"iso3": "BEL", "value": 400, "tonnes": 7}])
        self.assertNotIn("exports", out["GBR"]["all"], "antibiotics in bulk are outside chapter 30")

    def test_missing_weights_hide_the_tonnes_not_the_value(self):
        out, _ = self.tally(["2024", "56", "826", "300490", "90", "3"], ["2024", "56", "826", "300410", "10", ""])
        self.assertEqual(out["BEL"]["all"]["exports"]["years"]["2024"], {"value": 100, "tonnes": None})

    def test_a_tiny_flow_is_not_zero(self):
        out, _ = self.tally(["2024", "56", "826", "300490", "0.02", "0.001"])
        self.assertEqual(out["BEL"]["all"]["exports"]["years"]["2024"], {"value": 0.02, "tonnes": 0.001})

    def test_a_place_outside_the_atlas_is_a_partner_only(self):
        out, _ = self.tally(["2024", "490", "56", "300490", "5", "1"])
        self.assertEqual(set(out), {"BEL"})
        self.assertEqual(out["BEL"]["all"]["imports"]["partners"][0]["iso3"], "S19")

    def test_trade_reaches_the_country_file_and_nothing_else(self):
        atlas = build.build(TODAY)
        belgium = atlas["countries"]["BEL"]
        self.assertIn("exports", belgium["trade"]["all"])
        self.assertNotIn("trade", build.summary(belgium), "the shared file would let the map rank countries by trade")
        self.assertFalse([e for c in atlas["countries"].values() for x in c.get("cells", {}).values() for e in x["evidence"] if e["source_id"] in build.TRADE])

    def test_newest_release(self):
        self.assertEqual(trade.newest("BACI_HS22_V202501.zip BACI_HS22_V202601.zip BACI_HS17_V202701.zip"), "202601")
        with self.assertRaises(SystemExit):
            trade.newest("nothing here")


class Build(unittest.TestCase):
    def test_repository_data_builds(self):
        atlas = build.build(TODAY)
        brazil = atlas["countries"]["BRA"]
        self.assertEqual((brazil["regulatory"], brazil["transitional"]["authority"], "regulator" in brazil["overview"]["themes"]), ([], "ANVISA", False))
        self.assertEqual(atlas["scans"]["sources"]["modality/mab_mamm/commercial_ds"], ["openfda_labels", "dailymed", "ema_sites"])
        self.assertNotIn("modality/radio/commercial_ds", atlas["scans"]["sources"])
        items = atlas["taxonomy"]["modalities"]
        self.assertTrue(all(k.split("/")[1] in items for k in atlas["scans"]["sources"]))
        self.assertIn("MHRA", [r["authority"] for r in atlas["countries"]["GBR"]["regulatory"]])
        self.assertNotIn("ihme_gbd", atlas["sources"])
        self.assertTrue(all(c["region"] for c in atlas["countries"].values()))
        dates = [x["date"] for x in atlas["changes"]]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertTrue(all(x["change"] and None not in x for x in atlas["changes"]))

    def test_shared_file_is_a_summary_and_country_files_are_whole(self):
        atlas = build.build(TODAY)
        out = build.files(atlas | {"countries": {k: c | {"later": 1} for k, c in atlas["countries"].items()}, "indexes": {"names": {"a": 1}}})
        shared = out["atlas.json"]["countries"]
        self.assertEqual(set(shared), set(atlas["countries"]))
        self.assertEqual(out["index/names.json"], {"a": 1})
        listed = {(iso3, x["name"]) for iso3, c in atlas["countries"].items() for x in c.get("companies", [])}
        held = {(r["iso3"], name) for path, x in out.items() if path.startswith("company/") for name, where in x.items() for r in where}
        self.assertEqual(held, listed, "company files and country files name the same makers")
        self.assertEqual([build.shelf(n) for n in ("Pfizer", "3P Biopharmaceuticals", "Éclair", "\u00d8rsted")], ["P", "0", "E", "R"])
        for iso3, c in atlas["countries"].items():
            self.assertEqual(out[f"country/{iso3}.json"], c | {"later": 1})
            self.assertNotIn("later", shared[iso3], "new data stays out of the shared file unless added on purpose")
            for key, x in shared[iso3].get("cells", {}).items():
                self.assertNotIn("evidence", x)
                self.assertEqual(x["records"], len(c["cells"][key]["evidence"]))
            for q, a in shared[iso3]["profile"].items():
                self.assertNotIn("lines", a)
                self.assertEqual(a["headline"], c["profile"][q]["headline"])
        self.assertNotIn("indexes", out["atlas.json"])
        self.assertIn("treatment/solid_onc", atlas["indexes"]["topics"])

    def test_blocked_source_is_rejected(self):
        bad = {"iso3": "GBR", "source_id": "ihme_gbd"}
        with self.assertRaises(SystemExit):
            build.validate([], [], [bad], taxonomy(), {"GBR"}, {"ihme_gbd": {"status": "blocked"}})

    def test_trade_is_never_evidence(self):
        row = {"iso3": "BEL", "dimension": "modality", "item": "vaccine", "axis": "commercial_dp", "evidence_class": "proxy",
               "source_id": "baci", "record_url": "https://example.org", "record_date": "2026-01-22", "reviewed_on": ""}
        with self.assertRaisesRegex(SystemExit, "trade data"):
            build.validate([row], [], [], taxonomy(), {"BEL"}, {"baci": {"status": "live"}})

    def test_impossible_stage_rejected(self):
        row = ev() | {"iso3": "BEL", "dimension": "modality", "item": "sm_api", "axis": "commercial_dp", "record_url": "https://x"}
        with self.assertRaisesRegex(SystemExit, "has no 'commercial_dp' stage"):
            build.validate([row], [], [], taxonomy(), {"BEL"}, {"a": {"status": "live"}})

    def test_repeated_source_is_rejected(self):
        with self.assertRaises(SystemExit):
            build.by_source_id([{"source_id": "a"}, {"source_id": "a"}])


class BatchFiles(unittest.TestCase):
    def read(self, batches):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(common, "CURATED", Path(d)):
            for name, text in {"t.csv": "a,b\n1,2\n", **batches}.items():
                (Path(d) / name).parent.mkdir(exist_ok=True)
                (Path(d) / name).write_text(text, encoding="utf-8")
            return [(r["a"], r["b"]) for r in common.rows("t.csv")]

    def test_batches_follow_the_main_file_in_name_order(self):
        self.assertEqual(self.read({}), [("1", "2")])
        self.assertEqual(self.read({"t/2.csv": "a,b\n5,6\n", "t/1.csv": "a,b\n3,4\n"}), [("1", "2"), ("3", "4"), ("5", "6")])

    def test_rows_know_their_file_and_line(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(common, "CURATED", Path(d)):
            (Path(d) / "t").mkdir()
            for name in ("t.csv", "t/1.csv"):
                (Path(d) / name).write_text("a,b\n1,2\n", encoding="utf-8")
            self.assertEqual([build.row_label("t", r) for r in common.rows("t.csv")], ["t.csv line 2", "t/1.csv line 2"])

    def test_wrong_columns_are_rejected(self):
        for bad in ("a,c\n3,4\n", "a,b\n3,4,5\n", "a,b\n3\n"):
            with self.subTest(bad), self.assertRaises(SystemExit):
                self.read({"t/1.csv": bad})


class Changes(unittest.TestCase):
    def test_changes_are_newest_first_across_files(self):
        listed = [r["date"] for r in build.build(date(2026, 12, 31))["changes"]]
        self.assertEqual(listed, sorted(listed, reverse=True))
        self.assertEqual(len(listed), len(common.rows("changes.csv")))


class Download(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.atlas = build.build(date(2026, 12, 31))
        cls.terms = {r["source_id"]: r["terms_note"] for r in common.rows("sources.csv")}
        cls.sheets = {k: [dict(zip(t[0], r, strict=True)) for r in t[1:]] for k, t in download.tables(cls.atlas, cls.terms).items()}

    def test_held_back_sources_appear_nowhere(self):
        for sheet in ("evidence.csv", "sources.csv"):
            self.assertFalse({r["source_id"] for r in self.sheets[sheet]} & download.held_back(self.terms))
        self.assertFalse([k for k in self.sheets["countries.csv"][0] if "regulator" in k or "transitional" in k])

    def test_every_record_is_given_or_counted_as_left_out(self):
        cells = [x for c in self.atlas["countries"].values() for x in c.get("cells", {}).values()]
        self.assertEqual(len(self.sheets["entries.csv"]), len(cells))
        left_out = sum(r["records_left_out"] for r in self.sheets["entries.csv"])
        self.assertGreater(left_out, 0)
        self.assertEqual(len(self.sheets["evidence.csv"]) + left_out, sum(len(x["evidence"]) for x in cells))

    def test_every_record_has_its_source_listed(self):
        self.assertLessEqual({r["source_id"] for r in self.sheets["evidence.csv"]}, {r["source_id"] for r in self.sheets["sources.csv"]})

    def test_trade_matches_the_snapshot(self):
        snap = json.loads((common.REFRESHED / "trade.json").read_text(encoding="utf-8"))
        flows = [f for c in snap["countries"].values() for ways in c.values() for f in ways.values()]
        sheet = self.sheets["trade.csv"]
        self.assertEqual(len(sheet), sum(len(f["years"]) + len(f.get("partners", [])) for f in flows))
        self.assertAlmostEqual(sum(r["value_usd_thousands"] for r in sheet), sum(t["value"] for f in flows for t in [*f["years"].values(), *f.get("partners", [])]), places=2)
        self.assertNotIn("baci", {r["source_id"] for r in self.sheets["evidence.csv"]})

    def test_no_text_runs_as_a_formula(self):
        for name, sheet in self.sheets.items():
            for r in sheet:
                for v in r.values():
                    self.assertNotIn(str(v)[:1] or " ", "=+-@", f"{name}: {v}")

    def test_the_file_opens_and_states_the_licence(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "x" / "a.zip"
            download.write(self.atlas, self.terms, path)
            with zipfile.ZipFile(path) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(len(z.namelist()), 6)
                self.assertIn(download.LICENCE_URL, z.read("biocapability-atlas/README.txt").decode("utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
