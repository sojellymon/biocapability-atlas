import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import azerbaijan as az  # noqa: E402
import build  # noqa: E402


def entry(name="Metformin hydrochloride 500 mg", form="tabletlər", atc="A10BA02", made="Firma MMC, Gürcüstan", kind="Generik"):
    return {az.NAME: name, az.FORM: form, az.MAKER: made, az.CODE: atc, az.KIND: kind, az.SINCE: "01.07.2025"}


class Makers(unittest.TestCase):
    def test_counts_only_a_sole_maker(self):
        for made, want in {"Firma MMC, Gürcüstan": "GEO", "Firma, Ltd, TÜRKİYƏ": "TUR", "Firma, Belarus Respublikası": "BLR", "Firma MMC, Gürcüstan; Firma MMC, Gürcüstan": "GEO",
                           "Firma MMC, Gürcüstan; Başqa, Gürcüstan": None, "Firma Gürcüstan": None, "Firma, Heç yer": None, "": None}.items():
            with self.subTest(made):
                self.assertEqual(az.sole_maker(entry(made=made)), want)

    def test_broad_groups_need_two_medicines(self):
        self.assertEqual(az.tally([entry(), entry()]), {})
        self.assertEqual(az.tally([entry(), entry("Ramipril 5 mg", atc="C09AA05")]),
                         {"GEO": {"sm_dp/commercial_dp": {"medicines": 2, "stated": False, "examples": ["ramipril", "metformin hydrochloride"]}}})


class Entries(unittest.TestCase):
    def test_injections_are_read_as_fill_finish(self):
        got = az.tally([entry("Ceftriaxone 1 g", "inyeksiya üçün toz", "J01DD04"), entry("Cefepime 1 g", "İnfuziya üçün məhlul", "J01DE01")])
        self.assertEqual(list(got["GEO"]), ["fillfinish/commercial_dp"])

    def test_names_lose_strengths_and_mixtures_give_none(self):
        for text, want in {"Ramipril 5 mg": "ramipril", "Amoxicillin 500 mg, clavulanic acid 125 mg": "", "Each vial contains powder": "", "İbuprofen 200 mg": "ibuprofen"}.items():
            with self.subTest(text):
                self.assertEqual(az.name_of(entry(text)), want)

    def test_free_base_is_not_an_enzyme(self):
        self.assertNotIn("base", az.text_of(entry("Nicotine free base 2 mg")))

    def test_leaves_out_homeopathic_goods_and_solvents(self):
        self.assertEqual(list(az.medicines([entry(kind="Homeopatik"), entry("Water for injections 5 ml")])), [])

    def test_reads_cells_that_hold_line_breaks(self):
        [r] = az.table("\ufeffBPA,ATC\r\n\"Ramipril\n5 mg\",C09AA05\r\n".encode())
        self.assertEqual(r, {"BPA": "Ramipril\n5 mg", "ATC": "C09AA05"})


class Evidence(unittest.TestCase):
    def test_is_always_a_proxy(self):
        [e] = build.register_evidence("azerbaijan_makers", {"source_id": "s", "data_as_of": "2025-07-09", "countries": az.tally([entry(), entry("Ramipril 5 mg", atc="C09AA05")])})
        self.assertEqual((e["evidence_class"], e["record_url"]), ("proxy", az.PAGE))
        self.assertIn("It does not say what the maker does", e["summary"])


if __name__ == "__main__":
    unittest.main()
