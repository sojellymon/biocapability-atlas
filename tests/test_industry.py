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


if __name__ == "__main__":
    unittest.main()
