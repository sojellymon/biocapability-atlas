import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import patents  # noqa: E402


def filed(iso3, field, values):
    return [{"REF_AREA": iso3, "WIPO": field, "TIME_PERIOD": str(2014 + i), "OBS_VALUE": v} for i, v in enumerate(values)]


class Patents(unittest.TestCase):
    def test_adds_two_five_year_periods(self):
        years, got = patents.tally(filed("GBR", "WIPO_16", ["1"] * 5 + ["2.5"] * 5) + filed("GBR", "WIPO_15", ["0"] * 10), {"GBR"})
        self.assertEqual((years, got), ([2014, 2018, 2019, 2023], {"GBR": {"pharma": [5.0, 12.5], "biotech": [0.0, 0.0]}}))

    def test_a_missing_year_is_not_a_zero(self):
        _, got = patents.tally(filed("GBR", "WIPO_16", ["1"] * 10) + filed("FRA", "WIPO_16", ["1"] * 9 + [""]), {"GBR", "FRA"})
        self.assertEqual(set(got), {"GBR"})

    def test_groups_and_places_with_none_are_left_out(self):
        _, got = patents.tally(filed("OECD", "WIPO_16", ["9"] * 10) + filed("DJI", "WIPO_16", ["0"] * 10) + filed("GBR", "WIPO_16", ["1"] * 10), {"GBR", "DJI"})
        self.assertEqual(set(got), {"GBR"})


if __name__ == "__main__":
    unittest.main()
