import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import build  # noqa: E402
import colombia_makers  # noqa: E402
import common  # noqa: E402
import companies  # noqa: E402
import register_names as rn  # noqa: E402
import ukraine  # noqa: E402

NAMES = companies.Names(common.rows("company_names.csv"))


class Clean(unittest.TestCase):
    def test_legal_forms_plants_and_countries_go(self):
        for printed, want in {"Abdi İbrahim İlaç San. ve Tic. A.Ş.": "Abdi İbrahim İlaç", "MMC “Lekfarm”": "Lekfarm", "Sopharma AD": "Sopharma", "Pharmathen S.A., Yunanıstan": "Pharmathen",
                              "Vianex S.A. - Plant A": "Vianex", "MMC Healthcare Ltd": "MMC Healthcare", "KRKA d.d., Novo mesto": "KRKA d.d., Novo mesto", "Duopharma (M) Sdn Bhd": "Duopharma"}.items():
            with self.subTest(printed):
                self.assertEqual(companies.tidy(rn.clean(printed, {"yunanıstan"})), want)

    def test_descriptions_are_left_out(self):
        for printed in ("Federal Dövlət Müəssisəsi Kursk Biofabrikası", "Uzina de vitamine din Kiev SA", "Abdi İbrahim nümayəndəliyi", "S.A."):
            self.assertIsNone(rn.clean(printed), printed)

    def test_spellings_join(self):
        for a, b in (("Farmstandart-Leksredstva ASC", "Pharmstandard-Leksredstva"), ("Gedeon Rixter ASC", "Gedeon Richter Plc."), ("Hemofarm A.D.", "Hemofarm AD Vrsac")):
            self.assertEqual(NAMES.company(rn.clean(a)), NAMES.company(rn.clean(b)))


class Registers(unittest.TestCase):
    def test_ukrainian_names(self):
        for printed, want in {'ТОВ "Фармацевтична компанія "Здоров\'я"': "Zdorovia", 'АТ "Фармак"': "Farmak", 'ТОВ "Юрія-Фарм" (виробництво)': "Yuriia-Farm", "ДП без лапок": None}.items():
            with self.subTest(printed):
                self.assertEqual(ukraine.brand(printed), want)

    def test_colombian_names(self):
        for printed, want in {"TECNOQUIMICAS S.A. PLANTA JAMUNDI": "TECNOQUIMICAS", "VITALISS.A.C.I.PLANTA 8": "VITALIS", "QUIBI S.A. EN REESTRUCTURACION": "QUIBI", "LABORATORIOS DEMACLTDA": "LABORATORIOS DEMAC"}.items():
            with self.subTest(printed):
                self.assertEqual(rn.clean(colombia_makers.spaced(printed)), want)

    def test_a_colombian_product_with_two_makers_names_neither(self):
        row = {"expediente": "1", "atc": "A10BA02", "descripcionatc": "METFORMINA", "formafarmaceutica": "TABLETA", "tiporol": "FABRICANTE"}
        self.assertEqual(list(colombia_makers.named([row | {"nombrerol": "A"}, row | {"nombrerol": "B"}])), [])

    def test_only_cells_the_country_counts(self):
        found = [("GRC", "Alpha", "sm_dp/commercial_dp", "named", "a"), ("IND", "Beta", "sm_dp/commercial_dp", "named", "b"), ("GRC", None, "sm_dp/commercial_dp", "named", "c")]
        self.assertEqual(rn.gather(found, {"GRC": {"sm_dp/commercial_dp": {}}}), {"GRC": {"Alpha": {"sm_dp/commercial_dp": {"named": ["a"]}}}})

    def test_a_stated_step_is_official_and_a_bare_listing_is_not(self):
        snap = {"source_id": "s", "makers": {"GRC": {"Alpha": {"sm_dp/commercial_dp": {"stated": ["a"], "named": ["b"]}, "plasma/commercial_dp": {"named": ["c"]}}}}}
        self.assertEqual([(r[4], r[6][0]) for r in companies.register_records(snap, "u")], [("official", "A"), ("proxy", "C")])

    def test_snapshots_hold_no_addresses(self):
        for name in build.NAMING_REGISTERS:
            snap = json.loads((common.REFRESHED / f"{name}.json").read_text(encoding="utf-8"))
            self.assertTrue(snap["makers"], name)
            for firm in {f for firms in snap["makers"].values() for f in firms}:
                self.assertNotRegex(firm, r"@|\d{5,}|\b(Street|Road|Avenue)\b", firm)


if __name__ == "__main__":
    unittest.main()
