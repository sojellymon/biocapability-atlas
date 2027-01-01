import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import build  # noqa: E402
import colombia_makers as col  # noqa: E402


def product(code="A10BA02", name="METFORMINA", form="TABLETA RECUBIERTA"):
    return {"atc": code, "descripcionatc": name, "formafarmaceutica": form}


class Entries(unittest.TestCase):
    def test_reads_the_modality_from_code_name_and_form(self):
        for (code, name, form), want in {("A10BA02", "metformina", "TABLETA"): {"sm_dp"}, ("J01DD04", "ceftriaxona", "POLVO PARA SOLUCION INYECTABLE"): {"fillfinish"},
                                         ("H01BB02", "oxitocina", "SOLUCION INYECTABLE"): {"peptide", "fillfinish"}, ("V07AB", "agua", "SOLUCION INYECTABLE"): set(),
                                         ("J07BB02", "influenza", "SUSPENSION ORAL"): set(), ("V03AN01", "oxigeno", "GAS"): set()}.items():
            with self.subTest(name):
                self.assertEqual(col.items(code, name, form), want)

    def test_each_full_code_counts_once_and_broad_groups_need_two(self):
        self.assertEqual(col.tally([product(), product(form="TABLETA"), product("A10", "OTROS")]), {})
        self.assertEqual(col.tally([product(), product("C09AA05", "RAMIPRIL")]), {"sm_dp/commercial_dp": {"medicines": 2, "examples": ["ramipril", "metformina"]}})


class Evidence(unittest.TestCase):
    def test_is_official_and_for_colombia_only(self):
        [e] = build.colombia_evidence({"source_id": "s", "data_as_of": "2026-12-16", "countries": {"COL": col.tally([product(), product("C09AA05", "RAMIPRIL")])}})
        self.assertEqual((e["iso3"], e["evidence_class"]), ("COL", "official"))
        self.assertIn("2 medicines of this type licensed to be made in Colombia: ramipril and metformina (Spanish names). It does not show current output.", e["summary"])


if __name__ == "__main__":
    unittest.main()
