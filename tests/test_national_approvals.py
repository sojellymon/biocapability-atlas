import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import anvisa_classes  # noqa: E402
import atc  # noqa: E402
import national_approvals  # noqa: E402
import uk_approvals  # noqa: E402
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

    def test_brazil_counts_active_registrations_once_by_class(self):
        def row(name, cls, state="Ativo", kind="Genérico"):
            return {"SITUACAO_REGISTRO": state, "CATEGORIA_REGULATORIA": kind, "PRINCIPIO_ATIVO": name, "CLASSE_TERAPEUTICA": cls}
        got = anvisa_classes.tally([row("X", "ANTIDIABETICOS"), row("x ", "HIPOGLICEMIANTE ORAL"), row("Y", "ANTIDIABETICOS", "Inativo"), row("Z", "ANTINEOPLASICO"),
                                    row("H", "ANTIDIABETICOS", kind="DINAMIZADO"), row("", "ANTIDIABETICOS")])
        self.assertEqual((got["total"], got["placed"], got["area"], got["examples"]), (2, 1, {"metabolic": 1}, {"metabolic": ["x"]}))

    def test_brazil_classes_go_where_they_should(self):
        for cls, expected in {"ANTI-HIPERTENSIVOS SIMPLES": {"cardio"}, "ANTIEPILÉPTICOS": {"neuro"}, "ANTIDEPRESSIVOS": {"mental"}, "VACINAS": {"infect"}, "ANTINEOPLASICO": set(),
                              "ANTINFECCIOSOS TOPICOS PARA USO OFTALMICO": {"infect", "ophth"}, "ANALGESICOS NARCOTICOS": set(), "ANTINFLAMATORIOS ANTIREUMATICOS": set(),
                              "PRODUTOS PARA HEMODIALISE": {"renal"}, "MEDICACAO PARA TRATAMENTO DA ACIDOSE METABOLICA": set(), "ANTIULCEROSOS": {"gastro"},
                              "HORMONIOS SEXUAIS EXCLUSIVE OCITOCICOS": set(), "OCITOCICOS HORMONAIS": {"maternal"}, "RELAXANTES MUSCULARES": set(), "ANTIFIBRINOLITICOS": set(),
                              "SUBSTITUTOS DO PLASMA E EXPANSORES PLASMATICOS": set(), "IMUNOESTIMULANTES, EXCLUSIVE VACINAS E IMUNOGLOBULINAS": set(), "ANTIBIOTICOS ANTINEOPLASICOS": set()}.items():
            self.assertEqual(anvisa_classes.areas(cls), expected, cls)

    def test_uk_lists_give_one_line_per_ingredient(self):
        text = """   PL Number     Grant Date     MA Holder      Licensed Name(s)     Active Ingredient   Quantity
PL 01656/0493   01/12/2026    KRKA, D.D., NOVO MESTO           EMPAGLIFLOZIN KRKA 10 MG TABLETS       EMPAGLIFLOZIN        10         MILLIGRAMS   POM
PLGB 00057/1711   11/03/2022    PFIZER LIMITED     A LONG NAME THAT RUNS INTO THE NEXT COLUMN"""
        self.assertEqual(list(uk_approvals.grants(text)), [("PL01656/0493", "2026-12-01", "EMPAGLIFLOZIN")])

    def test_uk_places_an_ingredient_only_where_all_its_codes_agree(self):
        known = uk_approvals.codes([("A10BK03", "empagliflozin"), ("C07AA06", "TIMOLOL"), ("S01ED01", "TIMOLOL"), ("N02BE01", "PARACETAMOL")])
        rows = [("PL1", "2020-01-01", "EMPAGLIFLOZIN"), ("PL2", "2026-01-01", "Empagliflozin"), ("PL3", "2026-02-01", "TIMOLOL MALEATE"), ("PL4", "2026-03-01", "UNKNOWN"),
                ("PL5", "2026-04-01", "EMPAGLIFLOZIN"), ("PL5", "2026-04-01", "METFORMIN HYDROCHLORIDE"), ("PL6", "2026-05-01", "NO ACTIVES PRESENT")]
        self.assertEqual(uk_approvals.tally(rows, known), {"total": 3, "matched": 2, "placed": 1, "area": {"metabolic": 1}, "newest": {"metabolic": "2026-01-01"}, "examples": {"metabolic": ["empagliflozin"]}})
        self.assertEqual(uk_approvals.key("SODIUM CHLORIDE"), "sodium chloride")

    def test_uk_records_are_proxies(self):
        snap = {"source_id": "s", "regulator": "MHRA", "page": "https://example.org", "inferred": True, "data_as_of": "2026-12-14",
                "countries": {"GBR": {"area": {"renal": 1}, "examples": {"renal": ["cinacalcet"]}, "newest": {"renal": "2025-10-30"}}}}
        (row,) = national_approvals.evidence({"GBR": snap})
        self.assertEqual((row["evidence_class"], row["record_date"]), ("proxy", "2025-10-30"))
        self.assertIn("1 active ingredient in this area since January 2014: cinacalcet. Its lists name no disease", row["summary"])


if __name__ == "__main__":
    unittest.main()
