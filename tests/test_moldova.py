import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import build  # noqa: E402
import moldova  # noqa: E402


def entry(dci="Metforminum", form="comprimate filmate", atc="A10BA02", made="Firma SA, Ungaria", kind="generic"):
    return {"dci": dci, "denumireComerciala": "X", "formaFarmaceutica": form, "atc": atc, "firmaProducatoare": made, "medicamentType": kind}


class Makers(unittest.TestCase):
    def test_counts_only_a_sole_maker(self):
        for made, want in {"Firma SA, Ungaria": "HUN", "Firma SA, Ungaria; Firma SA, Ungaria": "HUN", "Firma SA, Ungaria; Alta SRL, Ungaria": None, "Firma SA, Ungaria; Alta SRL, India": None,
                           "Firma BV, Țările de Jos": "NLD", "Firma, Nicăieri": None, "": None}.items():
            with self.subTest(made):
                self.assertEqual(moldova.sole_maker(entry(made=made)), want)


class Entries(unittest.TestCase):
    def test_reads_the_modality_from_code_and_name(self):
        dp = "commercial_dp"
        for r, want in ((entry(), {("sm_dp", dp)}), (entry("Ceftriaxonum", "pulbere pentru soluţie injectabilă", "J01DD04"), {("fillfinish", dp)}),
                        (entry("Rituximabum", "concentrat pentru soluţie perfuzabilă", "L01FA01"), {("mab_mamm", dp), ("fillfinish", dp)}),
                        (entry("Liraglutidum", "soluţie injectabilă", "A10BJ02"), {("peptide", dp), ("fillfinish", dp)}),
                        (entry("Vaccin rotavirus", "suspensie orală", "J07BH01"), {("vaccine", dp)}), (entry("Interferonum alfa-2b", "supozitoare", "L03AB05"), set()),
                        (entry("Combinaţie"), set()), (entry("Aqua pro injectionibus", "solvent pentru uz parenteral", "V07AB"), set())):
            with self.subTest(r["dci"]):
                self.assertEqual(moldova.items(r), want)

    def test_leaves_out_herbal_homeopathic_and_bulk_goods(self):
        listed = [entry(), entry(kind="din plante"), entry(kind="homeopat"), entry("Final bulk for Rabies Human Monoclonal Antibody")]
        self.assertEqual(len(list(moldova.medicines(listed))), 1)

    def test_broad_groups_need_two_medicines(self):
        self.assertEqual(moldova.tally([entry(), entry()]), {})
        self.assertEqual(moldova.tally([entry(), entry("Ramiprilum", atc="C09AA05")]), {"HUN": {"sm_dp/commercial_dp": {"medicines": 2, "examples": ["ramiprilum", "metforminum"]}}})


class Evidence(unittest.TestCase):
    def test_is_always_a_proxy_and_says_why(self):
        [e] = build.moldova_evidence({"source_id": "s", "data_as_of": "2026-12-18", "countries": {"HUN": {"sm_dp/commercial_dp": {"medicines": 9, "examples": ["a", "b", "c"]}}}})
        self.assertEqual(e["evidence_class"], "proxy")
        self.assertIn("9 medicines of this type, such as a, b and c.", e["summary"])
        self.assertIn("may only release batches", e["summary"])


if __name__ == "__main__":
    unittest.main()
