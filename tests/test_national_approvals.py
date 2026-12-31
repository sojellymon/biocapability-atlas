import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import atc  # noqa: E402
import national_approvals  # noqa: E402
from common import taxonomy  # noqa: E402


class Atc(unittest.TestCase):
    def test_groups_are_real_areas_and_no_code_is_listed_twice_for_one(self):
        self.assertEqual(set(atc.GROUPS), set(taxonomy()["areas"]))
        for area, prefixes in atc.GROUPS.items():
            codes = prefixes.split()
            self.assertEqual(len(codes), len(set(codes)), area)

    def test_places_only_codes_that_point_to_an_area(self):
        for code, expected in {"A10BA02": {"metabolic"}, "L01FF02": {"solid_onc"}, "L01FC01": {"haem_onc"}, "J07BB02": {"infect"}, "A02BD07": {"gastro", "infect"},
                               "M09AX07": {"rare", "neuro"}, "N02BE01": set(), "L01DB01": set(), "H02AB06": set(), "L04AC03": set(), "B03XA06": set()}.items():
            self.assertEqual(atc.areas(code), expected, code)

    def test_counts_a_code_once_and_leaves_out_short_codes(self):
        got = atc.tally([("A10BA02", "METFORMIN"), ("a10ba02 ", "METFORMIN"), ("A10BA", "BIGUANIDES"), ("", ""), ("N02BE01", "PARACETAMOL"), ("A10BD07", "METFORMIN, COMBINATIONS")])
        self.assertEqual(got, {"total": 3, "placed": 2, "area": {"metabolic": 2}, "examples": {"metabolic": ["metformin"]}})


class NationalApprovals(unittest.TestCase):
    def test_canada_keeps_human_medicines(self):
        products = [{"drug_code": i, "class_name": c, "last_update_date": d} for i, c, d in
                    ((1, "Human", "2026-01-02"), (2, "Veterinary", "2026-03-01"), (3, "Radiopharmaceutical", "2026-01-01"), (4, "Disinfectant", "2025-01-01"))]
        classes = [{"drug_code": i, "tc_atc_number": f"A10BA0{i}", "tc_atc": "X"} for i in (1, 2, 3, 4, 5)]
        self.assertEqual(national_approvals.canada_products(products, classes), ("2026-03-01", [("A10BA01", "X"), ("A10BA03", "X")]))

    def test_records_are_official_approved_only_and_say_the_area_is_read_from_the_code(self):
        snap = {"source_id": "s", "regulator": "Agency", "page": "https://example.org", "basis": "ATC code", "data_as_of": "2026-12-30",
                "countries": {"CAN": {"area": {"renal": 1}, "examples": {"renal": ["sevelamer"]}}}}
        (row,) = national_approvals.evidence({"CAN": snap})
        self.assertEqual((row["iso3"], row["item"], row["axis"], row["evidence_class"]), ("CAN", "renal", "approved", "official"))
        self.assertIn("1 approved medicine in this area: sevelamer. The area is read from the ATC code", row["summary"])
        self.assertIn("does not show availability", row["summary"])

    def test_names_in_another_language_say_so(self):
        snap = {"source_id": "s", "regulator": "Agency", "page": "https://example.org", "basis": "drug class", "language": "Spanish", "data_as_of": "2026-12-30",
                "countries": {"COL": {"area": {"renal": 9}, "examples": {"renal": ["a", "b"]}}}}
        (row,) = national_approvals.evidence({"COL": snap})
        self.assertIn("9 approved medicines in this area, such as a and b (Spanish names). The area is read from the drug class Agency gives.", row["summary"])

    def test_singapore_names_lose_strengths_and_equivalents(self):
        for text, expected in {"DORZOLAMIDE HYDROCHLORIDE 22.26MG EQUIVALENT TO DORZOLAMIDE&&TIMOLOL MALEATE 6.8MG": "DORZOLAMIDE HYDROCHLORIDE and TIMOLOL MALEATE",
                               "Quetiapine fumarate eqv quetiapine": "Quetiapine fumarate", "ANTI-D (RH)": "ANTI-D", None: ""}.items():
            self.assertEqual(national_approvals.singapore_name(text), expected)


if __name__ == "__main__":
    unittest.main()
