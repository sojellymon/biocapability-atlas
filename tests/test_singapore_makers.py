import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import build  # noqa: E402
import kinds  # noqa: E402
import singapore_makers as sg  # noqa: E402

LOOKUP = {"greece": "GRC", "india": "IND", "switzerland": "CHE"}


def entry(maker="Alpha SA", where="Greece", name="METFORMIN HYDROCHLORIDE 500MG", atc="A10BA02", form="TABLET, FILM COATED"):
    return {"Manufacturer": maker, "Countryofmanufacturer": where, "Activeingredients": name, "ATCCode": atc, "Dosageform": form}


class Roles(unittest.TestCase):
    def test_reads_the_step_from_the_bracketed_note(self):
        for maker, want in {"Alpha (Bulk Production)": "stated", "Alpha (Fill and finish)": "stated", "Alpha (Drug product manufacturer)": "stated", "Alpha (Primary & secondary packager)": None,
                            "Alpha (Diluent manufacturer)": None, "Alpha (Intermediate manufacturer)": None, "Alpha (Sterilisation)": None, "Alpha": "named", "Alpha (Plant 2)": "named"}.items():
            with self.subTest(maker):
                self.assertEqual(sg.role(maker.lower()), want)


class Makers(unittest.TestCase):
    def found(self, r, others=()):
        return sg.makers(r, LOOKUP, sg.homes([r, *others], LOOKUP))

    def test_one_country_counts(self):
        self.assertEqual(self.found(entry()), {"GRC": "named"})
        self.assertEqual(self.found(entry("Alpha SA (Primary packager)")), {})

    def test_two_countries_need_the_firms_other_entries(self):
        both = entry("Alpha SA&&Beta AG (Secondary packager)", "Greece&&Switzerland")
        self.assertEqual(self.found(both), {})
        self.assertEqual(self.found(both, [entry()]), {"GRC": "named"})
        self.assertEqual(self.found(both, [entry(), entry(where="India")]), {}, "the firm's other entries disagree")

    def test_two_possible_makers_need_a_stated_step(self):
        others = [entry(), entry("Beta AG", "Switzerland")]
        self.assertEqual(self.found(entry("Alpha SA&&Beta AG", "Greece&&Switzerland"), others), {})
        self.assertEqual(self.found(entry("Alpha SA (Bulk production)&&Beta AG", "Greece&&Switzerland"), others), {"GRC": "stated"})

    def test_an_unknown_place_gives_nothing(self):
        self.assertEqual(self.found(entry(where="Greece&&European Union")), {})

    def test_broad_groups_need_two_medicines(self):
        self.assertEqual(sg.tally([entry(), entry(name="METFORMIN 850MG")], LOOKUP), {})
        got = sg.tally([entry(), entry(name="RAMIPRIL 5MG", atc="C09AA05")], LOOKUP)
        self.assertEqual(got, {"GRC": {"sm_dp/commercial_dp": {"medicines": 2, "stated": False, "examples": ["ramipril", "metformin hydrochloride"]}}})


class Kinds(unittest.TestCase):
    def test_type_comes_from_the_code_and_name(self):
        for name, atc, injected, want in (("metformin", "A10BA02", False, {"sm_dp"}), ("linezolid", "J01XX08", True, {"fillfinish"}), ("trastuzumab", "L01FD01", True, {"mab_mamm", "fillfinish"}),
                                          ("influenza virus", "J07BB02", True, {"vaccine", "fillfinish"}), ("tozinameran", "J07BN01", True, {"mrna", "fillfinish"}), ("killed bacteria", "J07AX", False, set()),
                                          ("fludeoxyglucose", "V09IX04", True, {"radio", "fillfinish"}), ("human albumin", "B05AA01", True, {"plasma", "fillfinish"})):
            with self.subTest(name):
                self.assertEqual(kinds.kinds(name, [atc], injected), want)

    def test_codes_are_cleaned(self):
        self.assertEqual(kinds.codes("[a10 ba02]&&C09AA05"), ["A10BA02", "C09AA05"])

    def test_stated_medicines_are_counted_alone_where_there_are_enough(self):
        rows = [("GRC", "sm_dp", how, n, n) for how, n in (("stated", "aaaaa"), ("stated", "bbbbb"), ("named", "ccccc"))]
        self.assertEqual(kinds.summarise(rows)["GRC"]["sm_dp/commercial_dp"], {"medicines": 2, "stated": True, "examples": ["aaaaa", "bbbbb"]})
        self.assertEqual(kinds.summarise(rows[1:])["GRC"]["sm_dp/commercial_dp"], {"medicines": 2, "stated": False, "examples": ["bbbbb", "ccccc"]})


class Evidence(unittest.TestCase):
    def test_official_only_where_a_step_is_stated(self):
        def record(stated, n=9):
            [e] = build.register_evidence("singapore_makers", {"source_id": "s", "data_as_of": "2026-08-07", "countries": {"GRC": {"sm_dp/commercial_dp": {"medicines": n, "stated": stated, "examples": ["a", "b"]}}}})
            return e
        self.assertEqual((record(True)["evidence_class"], record(False)["evidence_class"]), ("official", "proxy"))
        self.assertIn("names a maker here for 9 medicines of this type, such as a and b. It says production is done here.", record(True)["summary"])
        self.assertIn("for 2 medicines of this type: a and b. It does not say what the maker does", record(False, 2)["summary"])


if __name__ == "__main__":
    unittest.main()
