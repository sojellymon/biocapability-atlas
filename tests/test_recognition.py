import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipelines"))

import recognition  # noqa: E402
from common import rows  # noqa: E402

NAMES = {r["iso3"]: r["name"] for r in rows("countries.csv")}
LIVE = {r["source_id"]: {"status": "live"} for r in rows("recognition.csv")}


class Recognition(unittest.TestCase):
    def setUp(self):
        self.out = recognition.by_country(rows("recognition.csv"), NAMES, LIVE)

    def test_scope_differs_by_agreement(self):
        canada = self.out["CAN"][0]["text"]
        self.assertIn("leaves out plasma products, advanced therapies and active substances", canada)
        self.assertNotIn("leaves out", self.out["CHE"][0]["text"])

    def test_members_share_the_eu_agreements_and_others_say_nothing(self):
        self.assertEqual(len(recognition.EU), 27)
        self.assertIn("Japan, New Zealand, Switzerland and the United States", self.out["FRA"][0]["text"])
        self.assertEqual(self.out["IND"], [])

    def test_a_source_that_is_not_live_is_refused(self):
        with self.assertRaises(SystemExit):
            recognition.by_country(rows("recognition.csv"), NAMES, {})


if __name__ == "__main__":
    unittest.main()
