import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import insight  # noqa: E402
import korea_trials as kt  # noqa: E402
from common import taxonomy  # noqa: E402


def trial(date, phase="3상", developed="국외개발", title="a"):
    return {kt.APPROVED: date, kt.PHASE: phase, kt.DEVELOPED: developed, "title": title}


class KoreaTrials(unittest.TestCase):
    def sheet(self, *table):
        body = "".join("<row>" + "".join(f'<c r="{"ABC"[i]}{n}" t="inlineStr"><is><t>{v}</t></is></c>' for i, v in enumerate(row) if v) + "</row>" for n, row in enumerate(table, 1))
        path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "x.xlsx"
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{kt.XML[1:-1]}"><sheetData>{body}</sheetData></worksheet>')
        return str(path)

    def test_reads_a_sheet_with_an_empty_cell(self):
        got = list(kt.rows(self.sheet((kt.PHASE, kt.DEVELOPED, kt.APPROVED), ("1상", "", "2024-01-02"))))
        self.assertEqual(got, [{kt.PHASE: "1상", kt.DEVELOPED: "", kt.APPROVED: "2024-01-02"}])

    def test_stops_if_a_column_is_gone(self):
        with self.assertRaises(SystemExit):
            list(kt.rows(self.sheet((kt.PHASE, kt.APPROVED))))

    def test_phases(self):
        self.assertEqual([kt.phase(x) for x in ("1b상", "1/2a상", "2b/3상", "연구자 임상시험", "연장", "0상", "?")], ["1", "1/2", "2/3", "investigator", "extension", "0", "other"])

    def test_copies_are_counted_apart_and_repeats_once(self):
        a = trial("2024-01-02", developed=kt.HERE)
        got = kt.tally([a, dict(a), trial("2024-12-30"), trial("2024-05-01", kt.BIOEQUIVALENCE), trial("2025-01-05")])
        self.assertEqual(got, {"2024": {"trials": 2, "bioequivalence": 1, "home": 1, "phase": {"3": 2}}})  # 2025 is not a full year

    def test_the_trend_itself_does_not_move(self):
        rules, years = taxonomy()["profile_rules"] | {"min_trials": 20}, list(range(2016, 2026))
        c = {"trends": {"started": [50] * 10}}
        more = {"korea_trials": {"years": {"2016": {"trials": 600, "home": 300}, "2026": {"trials": 856, "home": 400}}}}
        plain, both = (insight.direction(x, None, rules, years) for x in (c, c | more))
        self.assertEqual((plain["headline"], plain["note"]), (both["headline"], both["note"]))
        self.assertIn("856 medicine trials in 2026 and 600 in 2016", both["lines"][-1][0])


if __name__ == "__main__":
    unittest.main()
