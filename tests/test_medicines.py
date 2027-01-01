import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import common  # noqa: E402
import medicines  # noqa: E402
import modalities  # noqa: E402
import shortages  # noqa: E402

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

    def test_products_that_rest_on_one_country(self):
        sites = {"medicines": {"humira": {"items": ["mab_mamm"], "countries": ["AUT", "USA"]}, "copy": {"items": ["mab_mamm"], "countries": ["AUT"]}, "gone": {"items": ["mab_mamm"], "countries": ["AUT"]}}}
        products = medicines.authorised(sites, self.LISTED | {"copy": ("Copy", "adalimumab", True)}, NAMES)
        self.assertEqual(medicines.places(products, ["mab_mamm"]), [["Copy", "mab_mamm", ["AUT"]], ["Humira", "mab_mamm", ["AUT", "USA"]]])
        made = {"Adalimumab": {}}
        medicines.add_eu(made, products)
        self.assertEqual(made["Adalimumab"]["eu"], {"products": 2, "single": 1, "biosimilars": 1, "countries": 2})
        said = [t for t, _ in modalities.concentrated("mab_mamm", products, {"AUT": {"name": "Austria"}, "USA": {"name": "United States"}})]
        self.assertIn("2 EU-authorised products of this type. For 1 of them, every maker named is in one country.", said[0])
        self.assertIn("none of 1 medicines", said[1])
        self.assertIn("a biosimilar, with the active substance made in Austria", said[2])
        self.assertEqual(modalities.concentrated("sm_api", products, {}), [])

    def test_real_snapshots(self):
        listed = medicines.ema_products(snapshot("ema"))
        sites = snapshot("ema_sites")
        missing = [slug for slug in sites["medicines"] if slug not in listed]
        self.assertLess(len(missing), 0.1 * len(sites["medicines"]), missing)  # a few leave the EU list between quarterly readings
        records = list(medicines.named({"ema_sites": sites, "who_makers": snapshot("who_makers"), "us_labels": snapshot("us_labels")}, listed))
        unnamed = {r[0] for r in records if not NAMES.medicine(r[0])}
        self.assertLess(len(unnamed), 10, unnamed)


class Shortages(unittest.TestCase):
    PACK = {"status": "Current", "generic_name": "Meperidine Hydrochloride Injection", "initial_posting_date": "05/30/2025", "update_date": "12/21/2026", "availability": "Available"}

    def test_fda_packs_are_grouped_and_other_statuses_left_out(self):
        got = shortages.fda([self.PACK, self.PACK | {"availability": "Unavailable, 45 days", "initial_posting_date": "01/02/2024"}, self.PACK | {"generic_name": "Old", "status": "Resolved"}, self.PACK | {"generic_name": "Gone", "status": "To Be Discontinued"}])
        self.assertEqual([(x["name"], x["since"], x["updated"], x["packs"], x["out"]) for x in got], [("Meperidine Hydrochloride Injection", "2024-01-02", "2026-12-21", 2, 1)])

    def test_a_shortage_reaches_its_medicine_page_only(self):
        made = {"Pethidine": {}}
        medicines.add_shortages(made, [{"source_id": "fda_shortages", "shortages": shortages.fda([self.PACK, self.PACK | {"generic_name": "Streptozocin Powder, For Solution"}])}], NAMES)
        self.assertEqual([(list(made), x["source_id"]) for x in made["Pethidine"]["shortages"]], [(["Pethidine"], "fda_shortages")])

    def test_an_eu_entry_reaches_every_substance_it_names(self):
        row = {"category": "Human", "medicine_affected": "ADHD medicines", "supply_shortage_status": "Shortage ongoing", "international_non_proprietary_name_inn_or_common_name": "atomoxetine;methylphenidate",
               "first_published_date": "18/12/2023", "last_updated_date": "", "shortage_url": "https://x"}
        got = shortages.ema([row, row | {"supply_shortage_status": "Shortage resolved"}])
        self.assertEqual([(x["since"], x["updated"]) for x in got], [("2023-12-18", "2023-12-18")])
        made = {"Atomoxetine": {}, "Methylphenidate": {}, "Heparin": {}}
        medicines.add_shortages(made, [{"source_id": "ema_shortages", "shortages": got}], NAMES)
        self.assertEqual([k for k, m in made.items() if m], ["Atomoxetine", "Methylphenidate"])


if __name__ == "__main__":
    unittest.main()
