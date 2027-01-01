import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import common  # noqa: E402
import medicines  # noqa: E402

TABLE = common.rows("medicine_names.csv")
NAMES = medicines.Names(TABLE)


def snapshot(name):
    return json.loads((common.REFRESHED / f"{name}.json").read_text(encoding="utf-8"))


class MedicineNames(unittest.TestCase):
    def same(self, *pairs):
        for printed, want in pairs:
            self.assertEqual(NAMES.medicine(printed), want, printed)

    def test_salts_strengths_and_forms_are_dropped(self):
        self.same(("metformin hydrochloride", "Metformin"), ("Moxifloxacin (hydrochloride) Tablet, Film-coated 400mg", "Moxifloxacin"), ("dexamethasone sodium phosphate", "Dexamethasone"),
                  ("ketoconazole cream, 2%", "Ketoconazole"), ("Artesunate Powder for solution for injection 60mg/vial", "Artesunate"), ("tenofovir disoproxil fumarate", "Tenofovir"))

    def test_simple_salts_are_the_medicine(self):
        self.same(("magnesium sulfate", "Magnesium sulfate"), ("potassium chloride", "Potassium chloride"), ("dimethyl fumarate", "Dimethyl fumarate"), ("calcium acetate", "Calcium acetate"))

    def test_us_suffix_of_a_biologic_is_dropped(self):
        self.same(("adalimumab-aqvh", "Adalimumab"), ("ado-trastuzumab emtansine", "Trastuzumab emtansine"), ("interferon beta-1a", "Interferon beta-1a"), ("trastuzumab and hyaluronidase-oysk", "Hyaluronidase and trastuzumab"))

    def test_combinations_match_whatever_the_order(self):
        self.same(("amoxicillin and clavulanate potassium", "Amoxicillin and clavulanic acid"), ("Clavulanic acid (potassium)/Amoxicillin (trihydrate)", "Amoxicillin and clavulanic acid"),
                  ("efavirenz;emtricitabine;tenofovir disoproxil", "Efavirenz, emtricitabine and tenofovir"),
                  ("Pyrimethamine/Sulfadoxine Tablet, Dispersible + Amodiaquine (hydrochloride) Tablet, Dispersible 25mg/500mg + 150mg", "Amodiaquine, pyrimethamine and sulfadoxine"))

    def test_unlike_medicines_stay_apart(self):
        for a, b in (("trastuzumab", "trastuzumab deruxtecan"), ("insulin glargine", "insulin lispro"), ("omeprazole", "esomeprazole"), ("haloperidol", "haloperidol decanoate"), ("tenofovir disoproxil", "tenofovir alafenamide"),
                     ("hepatitis a vaccine", "hepatitis b vaccine"), ("haemophilus influenzae type b", "influenza, seasonal")):
            self.assertNotEqual(NAMES.medicine(a), NAMES.medicine(b), (a, b))

    def test_vaccines_and_blood_products(self):
        self.same(("Influenza, seasonal (Trivalent)", "Influenza vaccine"), ("pandemic influenza vaccine (H5N1) (split virion, inactivated, adjuvanted)", "Pandemic influenza vaccine"),
                  ("Polio Vaccine - Oral (OPV) Trivalent", "Polio vaccine"), ("immune globulin subcutaneous, human-klhw", "Human normal immunoglobulin"), ("Diphtheria-Tetanus-Pertussis (whole cell)-Hepatitis B", "Diphtheria, tetanus and pertussis combination vaccine"))

    def test_table(self):
        names = [r["name"] for r in TABLE]
        self.assertEqual(len(names), len(set(names)))
        for r in TABLE:
            self.assertIn(r["kind"], ("name", "spelling"), r)
            self.assertNotIn(r["medicine"], set(names), f"{r['medicine']} is itself another name")


class ByMedicine(unittest.TestCase):
    LISTED = {"humira": ("Humira", "adalimumab", False)}

    def test_grouped_by_country_and_step_with_brands(self):
        records = [("adalimumab", "USA", "A Inc", ["mab_mamm"], "commercial_ds", "official", "ema_sites", ("Humira", "u1")), ("adalimumab-aqvh", "USA", "A, Inc.", ["fillfinish"], "commercial_dp", "proxy", "dailymed", ("Adalimumab-aqvh", "u2")),
                   ("adalimumab", "AUT", "B AG", ["mab_mamm"], "commercial_ds", "official", "ema_sites", ("Humira", "u1")), ("adalimumab", "AUT", "unknown", ["mab_mamm"], "commercial_ds", "official", "ema_sites", ("Humira", "u1"))]
        got = medicines.by_medicine(records, NAMES, {"A Inc": "A", "A, Inc.": "A", "B AG": "B"}, {"USA": "United States", "AUT": "Austria"}, self.LISTED)
        self.assertEqual(list(got), ["Adalimumab"])
        m = got["Adalimumab"]
        self.assertEqual((m["items"], m["brands"], [r["iso3"] for r in m["made"]]), (["fillfinish", "mab_mamm"], ["Humira"], ["AUT", "USA"]))
        self.assertEqual([(x["axis"], x["company"], x["examples"]) for x in m["made"][1]["makes"]], [("commercial_ds", "A", [["Humira", "u1"]]), ("commercial_dp", "A", [["Adalimumab-aqvh", "u2"]])])

    def test_real_snapshots(self):
        listed = medicines.ema_products(snapshot("ema"))
        sites = snapshot("ema_sites")
        missing = [slug for slug in sites["medicines"] if slug not in listed]
        self.assertLess(len(missing), 0.1 * len(sites["medicines"]), missing)  # a few leave the EU list between quarterly readings
        records = list(medicines.named({"ema_sites": sites, "who_makers": snapshot("who_makers"), "us_labels": snapshot("us_labels")}, listed))
        unnamed = {r[0] for r in records if not NAMES.medicine(r[0])}
        self.assertLess(len(unnamed), 10, unnamed)


if __name__ == "__main__":
    unittest.main()
