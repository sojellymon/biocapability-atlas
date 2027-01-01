import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import build  # noqa: E402
import who_deaths  # noqa: E402


def record(place, year, cause, value):
    return {"SpatialDim": place, "TimeDim": year, "Dim2": cause, "NumericValue": value}


class Burden(unittest.TestCase):
    def test_a_recent_year_for_a_few_countries_is_passed_over(self):
        full = [record(f"X{i}", 2019, cause, 20) for i in range(who_deaths.ENOUGH) for cause in who_deaths.CAUSES]
        year, got = who_deaths.tally(full + [record("X1", 2021, cause, 50) for cause in who_deaths.CAUSES], {"X1", "X2"})
        self.assertEqual((year, set(got), got["X1"]["cancer"]), (2019, {"X1", "X2"}, 0.2))

    def test_a_country_missing_a_cause_is_left_out(self):
        full = [record(f"X{i}", 2019, cause, 20) for i in range(who_deaths.ENOUGH) for cause in who_deaths.CAUSES]
        self.assertEqual(who_deaths.tally(full[1:], {"X0", "X1"})[1].keys(), {"X1"})

    def test_the_typical_share_uses_countries_with_enough_trials(self):
        deaths = lambda n: dict.fromkeys(("cancer", "cardio", "infect", "resp", "diabetes"), n)  # noqa: E731
        places = {"A": {"who_deaths": deaths(0.1), "trials": {"total": 50}}, "B": {"who_deaths": deaths(0.9), "trials": {"total": 3}}, "C": {"trials": {"total": 50}}}
        self.assertEqual({r["typical"] for r in build.burden(places, 20)}, {0.1})


if __name__ == "__main__":
    unittest.main()
