import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import common  # noqa: E402
import companies  # noqa: E402
import ema_sites  # noqa: E402
import who_makers  # noqa: E402

LOOKUP = common.country_lookup()
NAMES = companies.Names(common.rows("company_names.csv"))


class CompanyNames(unittest.TestCase):
    def test_legal_forms_and_notes_are_dropped(self):
        for printed, want in (("Laurus Labs Limited", "Laurus Labs"), ("Laurus Labs Ltd", "Laurus Labs"), ("Zhejiang Jiuzhou Pharmaceutical Co, Ltd", "Zhejiang Jiuzhou Pharmaceutical"),
                              ("BSP Pharmaceuticals S.p.A.", "BSP Pharmaceuticals"), ("Getz Pharma (Pvt) Limited", "Getz Pharma"), ("Novo Nordisk A/S", "Novo Nordisk"),
                              ("PT. Dankos Farma", "Dankos Farma"), ("M/s. Apitoria Pharma Private Limited", "Apitoria Pharma"), ("Krystal Biotech, Inc.", "Krystal Biotech"),
                              ("Demo SA", "Demo"), ("Medicare", "Medicare")):
            self.assertEqual(companies.tidy(printed), want, printed)

    def test_one_firm_many_spellings(self):
        for name in ("LONZA AG", "Lonza Biologics Tuas Pte. Ltd.", "Lonza Biologics plc"):
            self.assertEqual(NAMES.company(name), "Lonza")

    def test_unrelated_firms_stay_apart(self):
        self.assertNotEqual(NAMES.company("Merck Healthcare KGaA"), NAMES.company("Merck Sharp & Dohme LLC"))
        self.assertEqual(NAMES.company("Lonzadyne Ltd"), "Lonzadyne")

    def test_a_blank_company_is_left_out(self):
        self.assertIsNone(companies.Names([{"starts_with": "acme packaging", "company": ""}]).company("Acme Packaging Ltd"))

    def test_each_start_is_listed_once(self):
        starts = [companies.fold(r["starts_with"]) for r in common.rows("company_names.csv")]
        self.assertEqual(len(starts), len(set(starts)))


class ByCountry(unittest.TestCase):
    def test_grouped_sorted_and_counted_once_per_product(self):
        got = companies.by_country([
            ("CHE", "Lonza AG", "adc", "commercial_ds", "official", "s", ("B", "uB")), ("CHE", "LONZA AG", "adc", "commercial_ds", "official", "s", ("B", "uB")),
            ("CHE", "Lonza Ltd.", "adc", "commercial_ds", "official", "s", ("A", "uA")), ("CHE", "Acme AG", "vaccine", "commercial_dp", "proxy", "s", ("C", "uC"))], NAMES)
        self.assertEqual([c["name"] for c in got["CHE"]], ["Acme", "Lonza"])
        self.assertEqual(got["CHE"][1]["makes"], [{"item": "adc", "axis": "commercial_ds", "evidence_class": "official", "source_id": "s", "products": 2, "examples": [["A", "uA"], ["B", "uB"]]}])

    def test_real_snapshots_agree_on_countries(self):
        snap = json.loads((common.REFRESHED / "ema_sites.json").read_text(encoding="utf-8"))
        for slug, m in snap["medicines"].items():
            self.assertEqual({iso3 for _, iso3 in m["makers"]}, set(m["countries"]), slug)

    def test_no_addresses_or_contacts(self):
        for name in ("ema_sites", "who_makers"):
            snap = json.loads((common.REFRESHED / f"{name}.json").read_text(encoding="utf-8"))
            printed = {x[-2] for p in (snap.get("medicines") or snap["products"]).values() for x in p.get("makers", p.get("sites", ()))}
            for maker in printed:
                self.assertNotRegex(companies.tidy(maker), r"@|\d{4,}|\b(Street|Road|Avenue|Lane)\b", maker)


class EmaMakers(unittest.TestCase):
    def makers(self, text):
        return ema_sites.makers_in(text, LOOKUP | ema_sites.SPELLINGS)

    def test_name_is_the_first_line_and_country_ends_it(self):
        self.assertEqual(self.makers("Genentech, Inc.\n1 DNA Way\nCA 94080\nUSA\n\nand\n\nRoche Diagnostics GmbH\nNonnenwald 2\nGERMANY"),
                         [["Genentech, Inc.", "USA"], ["Roche Diagnostics GmbH", "DEU"]])

    def test_step_headings_are_not_companies(self):
        self.assertEqual(self.makers("Tablets\n\nNovo Nordisk A/S\nHallas Allé\nDenmark\n\nFermentation\nPfizer Inc\n1 Road\nUSA"), [["Novo Nordisk A/S", "DNK"], ["Pfizer Inc", "USA"]])

    def test_country_named_mid_address_or_twice(self):
        self.assertEqual(self.makers("Novartis Pte. Ltd.\nOperations Singapore\n8 Tuas Lane\nSingapore 636986\nSingapore\n\nLonza AG\nVisp\nSwitzerland"),
                         [["Lonza AG", "CHE"], ["Novartis Pte. Ltd.", "SGP"]])

    def test_two_columns(self):
        self.assertEqual(self.makers("Novo Nordisk A/S Novo Nordisk A/S\nNovo Allé Hallas Allé\nDenmark Denmark"), [["Novo Nordisk A/S", "DNK"]])


class WhoMakers(unittest.TestCase):
    def page(self, title, *sites):
        return f'<div class="x site-details-container"><div>{title}</div>' + "".join(
            f'<div class="field field--name-field-sit-org-name f">{n}</div><div class="field field--name-field-country-tx f">{c}</div>' for n, c in sites)

    def test_sites_by_step(self):
        page = self.page("API Manufacturing Site(s)", ("A &amp; B", "India")) + self.page("FPP Manufacturing Site(s)", ("C", "Spain"), ("C", "Spain"))
        self.assertEqual(who_makers.sites(page, LOOKUP), [["commercial_dp", "C", "ESP"], ["commercial_ds", "A & B", "IND"]])

    def test_other_sites_are_ignored(self):
        self.assertEqual(who_makers.sites(self.page("Contract Research Organisation(s)", ("C", "Spain")), LOOKUP), [])

    def test_sites_who_marks_as_not_making_it_are_left_out(self):
        snap = {"source_id": "who_pq", "products": {"/x": {"kind": "fpp", "product": "P Tablet", "items": {"commercial_dp": "sm_solid"}, "sites": [
            ["commercial_dp", "A Ltd (Diluent/solvent manufacturer only)", "IND"], ["commercial_dp", "B Ltd (Suspended)", "IND"], ["commercial_dp", "C (India) Ltd", "IND"]]}}}
        self.assertEqual([r[1] for r in companies.who_records(snap)], ["C (India) Ltd"])

    def test_a_site_without_a_country_does_not_borrow_one(self):
        self.assertEqual(who_makers.sites(self.page("FPP Manufacturing Site(s)", ("A", ""), ("C", "Spain")), LOOKUP), [["commercial_dp", "C", "ESP"]])


if __name__ == "__main__":
    unittest.main()
