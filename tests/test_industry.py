import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import industry  # noqa: E402


def cube(values, status):
    """Two places (Germany and the EU total) by two years."""
    index = lambda *names: {"category": {"index": {n: i for i, n in enumerate(names)}}}  # noqa: E731
    return {"id": ["geo", "time"], "size": [2, 2], "dimension": {"geo": index("DE", "EU27_2020"), "time": index("2023", "2024")}, "value": values, "status": status}


class Industry(unittest.TestCase):
    def test_latest_published_figure_with_its_flag(self):
        got, strange = industry.eurostat({"EMP_NR": cube({"0": 100, "1": 120, "3": 999}, {"1": "e"}), "AV_MEUR": cube({"0": 5}, {"1": "|C"})}, {"DEU"})
        self.assertEqual(got, {"DEU": {"people": {"value": 120, "year": 2024, "estimate": True}, "value": {"value": 5, "year": 2023}}})
        self.assertFalse(strange)

    def test_a_place_not_recognised_is_named_not_guessed(self):
        self.assertEqual(industry.eurostat({"EMP_NR": cube({"0": 1}, {})}, set()), ({}, {"DE"}))

    def test_oecd_keeps_both_ways_of_counting_research(self):
        row = {"REF_AREA": "BEL", "TIME_PERIOD": "2023", "OBS_VALUE": "4971.64", "OBS_STATUS": "", "UNIT_MULT": "6", "CRITERIA": "MA"}
        jobs = {"REF_AREA": "BEL", "TIME_PERIOD": "2024", "OBS_VALUE": "30.9", "OBS_STATUS": "E", "UNIT_MULT": "3"}
        got = industry.oecd([row, row | {"CRITERIA": "IO", "OBS_VALUE": "6845.9"}, row | {"TIME_PERIOD": "2024", "OBS_VALUE": ""}], [jobs], {"BEL"})
        self.assertEqual(got["BEL"], {"research": {"value": 4971.6, "year": 2023}, "research_for": {"value": 6845.9, "year": 2023}, "people": {"value": 30900, "year": 2024, "estimate": True}})
        with self.assertRaises(SystemExit):
            industry.oecd([], [jobs | {"UNIT_MULT": "0"}], {"BEL"})


if __name__ == "__main__":
    unittest.main()
