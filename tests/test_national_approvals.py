import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipelines"))
import anvisa_classes  # noqa: E402
import atc  # noqa: E402
import japan_approvals  # noqa: E402
import korea_approvals  # noqa: E402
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
                               "M09AX07": {"rare", "neuro"}, "N02BE01": set(), "L01DB01": set(), "H02AB06": set(), "L04AC03": set(), "B03XA06": set(), "M09AX01": set(), "A16AX01": set()}.items():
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

    def test_switzerland_keeps_human_medicines_for_the_swiss_market(self):
        def medicine(n, use="HAM", state="Z", kind="S"):
            return {"ZULASSUNGSNUMMER": n, "VERWENDUNG": use, "ZULASSUNGSSTATUS": state, "HEILMITTEL_CODE": kind, "ATC_CODE": f"A10BA0{n}"}
        medicines = [medicine("1"), medicine("2", use="TAM"), medicine("3", state="D"), medicine("4", kind="H"), medicine("5"), medicine("6", state="B"), medicine("7")]
        sequences = [{"ZULASSUNGSNUMMER": str(n), "ZULASSUNGSSTATUS": "Z", "ZULASSUNGSART": "E" if n == 5 else "H"} for n in range(1, 7)]
        self.assertEqual(national_approvals.switzerland_products(medicines, sequences, {"A10BA01": "METFORMIN"}), [("A10BA01", "METFORMIN"), ("A10BA06", "")])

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


def page(*words, width=976):
    """A page as pdftotext -bbox prints it: each item is left, top and a phrase."""
    out = [f'width="{width}" height="1380">']
    for left, top, phrase in words:
        for word in phrase.split():
            out.append(f'<word xMin="{left}" yMin="{top}" xMax="{left + 5 * len(word)}" yMax="{top + 8}">{word}</word>')
            left += 5 * len(word) + 2
    return "\n".join(out)


class Japan(unittest.TestCase):
    HEAD = [(165, 90, "Approval Date"), (487, 90, "Approval/"), (560, 90, "(underlined: new active"), (581, 102, "ingredient)"), (758, 90, "Notes")]

    def test_reads_columns_wrapped_cells_and_rows_that_run_on(self):
        first = page(*self.HEAD, (165, 120, "May 11, 2026"), (236, 120, "1"), (264, 120, "Brand"), (483, 120, "Approval"), (554, 120, "Alpha"), (656, 120, "A drug indicated for"),
                     (554, 132, "sodium"), (656, 132, "asthma."), (165, 160, "Oct. 19,"), (236, 160, "2"), (264, 160, "Other"), (483, 160, "Change"), (554, 160, "Beta"), (656, 160, "A drug for"), (165, 172, "2007"))
        second = page(*self.HEAD, (656, 120, "gout."), (165, 150, "Jun. 2, 2026"), (483, 150, "Approval"), (554, 150, "Gamma"), (656, 150, "A drug."))
        self.assertEqual(list(japan_approvals.approvals([first, second])),
                         [("2026-05-11", "Alpha sodium", "A drug indicated for asthma."), ("2007-10-19", "Beta", "A drug for gout."), ("2026-06-02", "Gamma", "A drug.")])

    def test_reads_smaller_pages_and_short_dates(self):
        small = page((76, 83, "26-Jul-06"), (298, 83, "Partial"), (339, 83, "Delta"), (400, 83, "Drugs for epilepsy."), width=595.2)
        self.assertEqual(list(japan_approvals.approvals([small])), [("2006-07-26", "Delta", "Drugs for epilepsy.")])

    def test_limits_on_who_may_have_it_are_not_uses(self):
        for note, kept, dropped in (("Drugs for the treatment of obesity. For use only in patients with hypertension.", "obesity", "hypertension"),
                                    ("A drug for asthma (for use only in patients with diabetes (type 2)). [Orphan drug]", "asthma", "diabetes"),
                                    ("Drugs for rejection in kidney transplantation and heart transplantation.", "kidney transplantation", "heart")):
            got = japan_approvals.use(note)
            self.assertIn(kept, got)
            self.assertNotIn(dropped, got)

    def test_counts_an_ingredient_once_with_every_use(self):
        got = japan_approvals.tally([("2020-01-01", "Alpha (genetical recombination)", "A drug for asthma."), ("2024-01-01", "Alpha", "A drug for gout."), ("2025-01-01", "Alpha", "A drug with a new dosage."),
                                     ("2021-01-01", "N/A for this combination drug", "For dialysis."), ("2022-01-01", "Beta/Gamma", "For gout."), ("2023-01-01", "Gamma/Beta", "For gout.")])
        self.assertEqual((got["total"], got["unnamed"], got["placed"], got["area"], got["newest"]),
                         (2, 1, 2, {"metabolic": 2, "resp": 1}, {"metabolic": "2024-01-01", "resp": "2020-01-01"}))

    def test_records_are_official_and_dated_by_the_latest_approval(self):
        snap = {"source_id": "s", "regulator": "Japan's PMDA", "page": "https://example.org", "stated_use": True, "data_as_of": "2026-06-19",
                "countries": {"JPN": {"area": {"renal": 1}, "examples": {"renal": ["bixalomer"]}, "newest": {"renal": "2025-10-30"}}}}
        (row,) = national_approvals.evidence({"JPN": snap})
        self.assertEqual((row["evidence_class"], row["record_date"]), ("official", "2025-10-30"))
        self.assertIn("1 medicine approved for a use in this area since April 2004: bixalomer. The area is read from the use the list states", row["summary"])


class Korea(unittest.TestCase):
    def test_counts_current_home_market_products_once(self):
        def row(product, code, cancelled="", name="약", note="", reason=""):
            return {"품목기준코드": product, "국제표준코드(ATC코드)": code, "취소일자": cancelled, "한글상품명": name, "비고": note, "일련번호생략사유": reason}
        rows = [row("1", "A10BA02"), row("1", "A10BA02"), row("2", "J01CA04", "2020-01-01"), row("3", "J01CA04", name="약(수출용)"), row("4", "J01CA04", note="수출용"),
                row("5", "J01CA04", reason="수출용의약품"), row("6", "a10bk03 ")]
        self.assertEqual(list(korea_approvals.products(rows, {"A10BA02": "metformin"})), [("A10BA02", "metformin"), ("A10BK03", "")])


if __name__ == "__main__":
    unittest.main()
