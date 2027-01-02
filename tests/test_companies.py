import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import anvisa_gmp  # noqa: E402
import common  # noqa: E402
import companies  # noqa: E402
import ema_sites  # noqa: E402
import us_labels  # noqa: E402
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

    def test_places_after_the_legal_form_are_dropped(self):
        for printed, want in (("CIPLA LIMITED GOA", "CIPLA"), ("Gland Pharma Limited-Dundigal", "Gland Pharma"), ("Orient Pharma Co., Ltd. Yunlin Plant", "Orient Pharma"),
                              ("Excella GmbH & Co. KG Nürnberger Str. 12 90537 Feucht Germany", "Excella"), ("N-Molecular Inc. dba SOFIE", "N-Molecular")):
            self.assertEqual(companies.tidy(printed), want, printed)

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
        records = [
            ("CHE", "Lonza AG", "adc", "commercial_ds", "official", "s", ("B", "uB")), ("CHE", "LONZA AG", "adc", "commercial_ds", "official", "s", ("B", "uB")),
            ("CHE", "Lonza Ltd.", "adc", "commercial_ds", "official", "s", ("A", "uA")), ("CHE", "Acme AG", "vaccine", "commercial_dp", "proxy", "s", ("C", "uC"))]
        got = companies.by_country(records, companies.spellings((r[1] for r in records), NAMES))
        self.assertEqual([c["name"] for c in got["CHE"]], ["Acme", "Lonza"])
        self.assertEqual(got["CHE"][1]["makes"], [{"item": "adc", "axis": "commercial_ds", "evidence_class": "official", "source_id": "s", "products": 2, "examples": [["A", "uA"], ["B", "uB"]]}])

    def test_real_snapshots_agree_on_countries(self):
        snap = json.loads((common.REFRESHED / "ema_sites.json").read_text(encoding="utf-8"))
        for slug, m in snap["medicines"].items():
            self.assertEqual({iso3 for _, iso3 in m["makers"]}, set(m["countries"]), slug)

    def test_no_addresses_or_contacts(self):
        for name in ("ema_sites", "who_makers", "us_labels", "anvisa_gmp"):
            snap = json.loads((common.REFRESHED / f"{name}.json").read_text(encoding="utf-8"))
            printed = {x[-2] for p in (snap.get("medicines") or snap.get("products") or {}).values() for x in p.get("makers", p.get("sites", ()))}
            if name == "us_labels":
                printed = {firm for firms in snap["countries"].values() for firm in firms}
            for maker in printed | {c[0] for c in snap.get("certificates", ())}:
                self.assertNotRegex(companies.tidy(maker), r"@|\d{4,}|\b(Street|Road|Avenue|Lane)\b", maker)


class HandRecords(unittest.TestCase):
    ROW = {"iso3": "NLD", "company": "Alpha", "item": "vaccine", "axis": "clinical_ds", "covers": "Polio vaccine", "evidence_class": "proxy", "source_id": "s", "record_url": "https://a.org", "record_date": "2026-01-01"}
    TAX = json.loads((common.CURATED / "taxonomy.json").read_text(encoding="utf-8"))

    def read(self, **changes):
        return list(companies.hand_records([self.ROW | changes], self.TAX, {"NLD"}, {"s": {"status": "live"}, "t": {"status": "next"}}))

    def test_a_record_names_its_maker(self):
        self.assertEqual(self.read(), [("NLD", "Alpha", "vaccine", "clinical_ds", "proxy", "s", ("Polio vaccine", "https://a.org"))])

    def test_an_undated_record_may_be_indirect_evidence_only(self):
        self.assertEqual(len(self.read(record_date="")), 1)

    def test_a_faulty_line_stops_the_build(self):
        for changes in ({"iso3": "XXX"}, {"item": "x"}, {"evidence_class": "x"}, {"source_id": "t"}, {"record_url": "http://a.org"}, {"record_date": "2026"}, {"record_date": "", "evidence_class": "official"}, {"covers": ""}, {"company": " "}):
            with self.subTest(changes), self.assertRaises(SystemExit):
                self.read(**changes)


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


class AnvisaCertificates(unittest.TestCase):
    API = {"NO_TIPO_CERTIFICADO": "CBPF", "STATUS": "VALIDO", "DT_VALIDADE": "02/01/2027 00:00:00", "NU_PROCESSO": "1", "RAZAOSOCIAL_INSPECIONADA": "ACME LTD. (UNIT 2) - B0001",
           "NO_PAIS_INSPECIONADA": "CHINA, REPÚBLICA POPULAR", "ASSUNTO": "70158 - INSUMOS FARMACÊUTICOS - Certificação para Indústria Internacional - síntese química"}
    DRUG = {"NO_TIPO_CERTIFICADO": "CBPF", "STATUS": "VALIDO", "DT_VALIDADE": "02/01/2027 00:00:00", "NU_PROCESSO": "2", "RAZAOSOCIAL": "ACME S/A", "PAIS": "BRASIL",
            "ETAPASFABRICACAO": "Embalagem primária,Granel", "LINHACBPF": "Sólidos não estéreis", "TIPOPETICAO": "Medicamentos sintéticos"}

    def read(self, step, **change):
        row = (self.API if step == "commercial_ds" else self.DRUG) | change
        return list(anvisa_gmp.certificates(step, [row], date(2027, 1, 1)))

    def test_name_country_and_kind(self):
        self.assertEqual(self.read("commercial_ds"), [["ACME LTD.", "CHN", "sm_api", "commercial_ds", "1", "2027-02-01"]])
        self.assertEqual(self.read("commercial_dp"), [["ACME S/A", "BRA", "sm_dp", "commercial_dp", "2", "2027-02-01"]])
        self.assertEqual(self.read("commercial_dp", LINHACBPF="Produtos estéreis", TIPOPETICAO="Medicamentos biológicos")[0][2], "fillfinish")

    def test_what_is_left_out(self):
        for change in ({"DT_VALIDADE": "12/31/2026 00:00:00"}, {"DT_VALIDADE": ""}, {"STATUS": "CANCELADO"}, {"NO_TIPO_CERTIFICADO": "CBPDA"}):
            self.assertEqual(self.read("commercial_ds", **change), [], change)
            self.assertEqual(self.read("commercial_dp", **change), [], change)
        self.assertEqual(self.read("commercial_ds", ASSUNTO="70422 - INSUMOS FARMACÊUTICOS ATIVOS BIOLÓGICOS - Renovação"), [])
        for change in ({"ETAPASFABRICACAO": "Embalagem secundária"}, {"LINHACBPF": "Gases Medicinais"}, {"TIPOPETICAO": "Medicamentos biológicos"}):
            self.assertEqual(self.read("commercial_dp", **change), [], change)

    def test_a_taiwan_address_beats_the_stated_country(self):
        self.assertEqual(self.read("commercial_ds", RAZAOSOCIAL_INSPECIONADA="SCINOPHARM TAIWAN LTD. - B0244")[0][1], "TWN")


class LicensedMakers(unittest.TestCase):
    ROW = {"iso3": "GHA", "company": "Acme Limited", "item": "sm_dp", "axis": "commercial_dp", "covers": "oral medicines", "valid_to": "2027-02-02", "source_id": "s", "record_url": "https://x", "record_date": "2026-09-04"}

    def read(self, **change):
        return list(companies.licensed_records([self.ROW | change], common.taxonomy(), {"GHA"}, {"s": {"status": "live"}}))

    def test_a_licence_prints_its_last_valid_day(self):
        self.assertEqual(self.read()[0][-1], ("Licence for oral medicines, valid to 2 Feb 2027", "https://x"))

    def test_bad_rows_stop_the_build(self):
        for change in ({"iso3": "XXX"}, {"item": "x"}, {"axis": "x"}, {"source_id": "x"}, {"record_url": "http://x"}, {"valid_to": ""}, {"company": ""}, {"covers": ""}):
            with self.assertRaises(SystemExit, msg=change):
                self.read(**change)


class StatedCapacity(unittest.TestCase):
    ROW = {"iso3": "IRL", "company": "A", "item": "mab_mamm", "axis": "commercial_ds", "quote": "about 5 liters", "source_id": "s", "record_url": "https://x", "record_date": "2025-12-31"}

    def read(self, **change):
        return companies.stated_capacity([self.ROW | change], common.taxonomy(), {"IRL"}, {"s": {"status": "live"}})

    def test_the_quote_is_kept_word_for_word(self):
        self.assertEqual(self.read()["IRL"][0]["quote"], "about 5 liters")

    def test_bad_rows_stop_the_build(self):
        for change in ({"iso3": "XXX"}, {"item": "x"}, {"axis": "x"}, {"quote": "large"}, {"source_id": "x"}, {"record_url": "http://x"}, {"record_date": "2025"}, {"company": ""}):
            with self.assertRaises(SystemExit, msg=change):
                self.read(**change)


NDC = 'codeSystem="2.16.840.1.113883.6.69"'


class UsLabels(unittest.TestCase):
    def label(self, approval="NDA", firms=(("1", "A Ltd", "MANUFACTURE"),)):
        listed = "".join(
            f'<assignedEntity><assignedOrganization><id extension="{duns}"/><name>{name}</name></assignedOrganization><performance><actDefinition>'
            f'<code displayName="{step}"/><product><manufacturedProduct><manufacturedMaterialKind><code code="9-9" {NDC}/></manufacturedMaterialKind></manufacturedProduct></product>'
            f"</actDefinition></performance></assignedEntity>" for duns, name, step in firms)
        return us_labels.read(f"""<document xmlns="urn:hl7-org:v3"><author><assignedEntity><representedOrganization>{listed}</representedOrganization></assignedEntity></author>
            <subject><manufacturedProduct><manufacturedProduct><code code="9-9" {NDC}/><name>Brand</name><asEntityWithGeneric><genericMedicine><name>Testinib</name></genericMedicine></asEntityWithGeneric></manufacturedProduct>
            <subjectOf><approval><code displayName="{approval}"/></approval></subjectOf>
            <consumedIn><substanceAdministration><routeCode displayName="ORAL"/></substanceAdministration></consumedIn></manufacturedProduct></subject></document>""".encode())

    def test_only_making_steps_count(self):
        got = self.label(firms=(("1", "A Ltd", "MANUFACTURE"), ("2", "B Ltd", "API MANUFACTURE"), ("3", "C Ltd", "PACK"), ("4", "D Ltd", "REPACK"), ("5", "E Ltd", "ANALYSIS")))
        self.assertEqual(got["makers"], [("1", "A Ltd", "commercial_dp", "testinib"), ("2", "B Ltd", "commercial_ds", "testinib")])

    def test_unapproved_medicines_are_left_out(self):
        self.assertEqual(self.label(approval="unapproved drug other")["makers"], [])

    def test_unregistered_makers_are_left_out_not_guessed(self):
        label = self.label(firms=(("1", "Alfa Ltd", "MANUFACTURE"), ("2", "Beta Ltd", "MANUFACTURE"))) | {"id": "x", "kind": ""}
        got, matched = us_labels.tally({"x": label}, {"000000001": "IND"}, {"IND"})
        self.assertEqual(got, {"IND": {"Alfa": {"sm_dp/commercial_dp": {"testinib": "x"}}}})
        self.assertEqual(matched, {"matched": 1, "unmatched": 1})

    def test_a_number_in_two_countries_is_dropped(self):
        lines = ["DUNS_NUMBER\tADDRESS", "1\tX, India (IND)", "1\tY, China (CHN)", "2\tZ, Spain (ESP)"]
        self.assertEqual(us_labels.registered(lines), {"000000002": "ESP"})

    def test_modality_from_the_name(self):
        for name, step, kind, injected, want in (
                ("pembrolizumab", "commercial_ds", "", True, ["mab_mamm"]), ("fludeoxyglucose f-18", "commercial_dp", "", True, ["radio"]), ("vitamin b12", "commercial_dp", "", False, ["sm_dp"]),
                ("zoledronic acid", "commercial_dp", "", True, ["fillfinish"]), ("reconstituted air", "commercial_dp", "", False, []), ("hepatitis b vaccine", "commercial_dp", "vaccine", True, ["vaccine", "fillfinish"])):
            self.assertEqual(us_labels.items(name, step, kind, injected), want, name)


if __name__ == "__main__":
    unittest.main()
