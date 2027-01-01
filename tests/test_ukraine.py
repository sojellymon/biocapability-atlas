import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import build  # noqa: E402
import ukraine  # noqa: E402


def entry(inn="метформін", form="таблетки", code="A10BA02", made=(("Фірма (виробництво за повним циклом)", "Індія"),), **more):
    r = {"Міжнародне непатентоване найменування": inn, "Форма випуску": form, "Код АТС 1": code, "Код АТС 2": "", "Код АТС 3": "", "Кількість виробників": str(len(made)),
         "ЛЗ біологічного походження": "Ні", "ЛЗ рослинного походження": "Ні", "Тип ЛЗ": "Звичайний", "Дострокове припинення": "Ні", "Гомеопатичний ЛЗ": "Ні", "Дата закінчення": "необмежений"}
    for n in range(1, 6):
        r[f"Виробник {n}: назва українською"], r[f"Виробник {n}: країна"] = made[n - 1] if n <= len(made) else ("", "")
    return r | more


class Steps(unittest.TestCase):
    def test_only_a_production_step_counts(self):
        for said, want in {"виробництво за повним циклом": True, "повний виробничий процес": True, "виробництво in bulk, контроль якості": True, "формування, наповнення та ліофілізація вакцини": True,
                           "випуск серії": False, "вторинне пакування, контроль якості": False, "виробник, відповідальний за випуск серії": False, "пакування із форми in bulk": False,
                           "виробництво розчинника": False, "повний цикл, за винятком випуску серії": True, "тест на імуноактивність": False, "дослідження стерильності": False}.items():
            with self.subTest(said):
                self.assertIs(ukraine.step(f"Фірма ({said})"), want)
        self.assertIsNone(ukraine.step("Фірма"))

    def test_firms_and_countries_are_paired_only_when_they_match_up(self):
        self.assertEqual(ukraine.makers(entry(made=(("А / Б", "Індія / Китай"),))), [("А", "IND"), ("Б", "CHN")])
        self.assertEqual(ukraine.makers(entry(made=(("А", "Індія / Китай"),))), [])


class Entries(unittest.TestCase):
    def test_reads_the_modality_from_code_and_name(self):
        for r, want in ((entry("metformin"), {("sm_dp", "commercial_dp")}), (entry("ceftriaxone", "порошок для розчину для ін'єкцій", "J01DD04"), {("fillfinish", "commercial_dp")}),
                        (entry("influenza, inactivated", "суспензія", "J07BB02"), {("vaccine", "commercial_dp")}), (entry("metformin", "порошок (субстанція)", ""), {("sm_api", "commercial_ds")}),
                        (entry("metformin", **{"ЛЗ рослинного походження": "Так"}), set()), (entry("Comb drug"), set())):
            self.assertEqual(ukraine.items(r), want)

    def test_leaves_out_what_is_no_longer_in_force(self):
        rows = [entry(), entry(**{"Дострокове припинення": "Так"}), entry(**{"Гомеопатичний ЛЗ": "Так"}), entry(**{"Дата закінчення": "01.01.2026"}), entry(**{"Дата закінчення": "01.01.2027"})]
        self.assertEqual(len(list(ukraine.current(rows, "2026-06-01"))), 2)

    def test_broad_groups_need_two_medicines_and_releasers_never_count(self):
        self.assertEqual(ukraine.tally([entry("metformin")]), {})
        two = [entry("metformin"), entry("ramipril", code="C09AA05")]
        self.assertEqual(ukraine.tally(two), {"IND": {"sm_dp/commercial_dp": {"medicines": 2, "stated": True, "examples": ["ramipril", "metformin"]}}})
        self.assertEqual(ukraine.tally([r | {"Виробник 1: назва українською": "Фірма (випуск серії)"} for r in two]), {})
        self.assertFalse(ukraine.tally([r | {"Виробник 1: назва українською": "Фірма"} for r in two])["IND"]["sm_dp/commercial_dp"]["stated"])

    def test_approvals_leave_out_active_ingredients(self):
        self.assertEqual(list(ukraine.approved([entry("metformin"), entry("metformin", "субстанція")])), [("A10BA02", "metformin")])


class Evidence(unittest.TestCase):
    def test_a_stated_step_is_official_and_a_bare_name_is_a_proxy(self):
        snap = {"source_id": "s", "data_as_of": "2026-01-21", "countries": {"IND": {"sm_dp/commercial_dp": {"medicines": 9, "stated": True, "examples": ["a", "b", "c"]},
                                                                                   "sm_api/commercial_ds": {"medicines": 2, "stated": False, "examples": ["a", "b"]}}}}
        one, two = build.ukraine_evidence(snap)
        self.assertEqual((one["evidence_class"], two["evidence_class"]), ("official", "proxy"))
        self.assertIn("9 medicines of this type, such as a, b and c.", one["summary"])
        self.assertIn("may only release batches", two["summary"])
        self.assertIn("does not show current output", one["summary"])


if __name__ == "__main__":
    unittest.main()
