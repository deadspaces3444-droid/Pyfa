import json
from pathlib import Path
import unittest

from fleet_advisor_3d.zkillboard import BattleReportError, _safe_https, normalize_report

FIXTURES = Path(__file__).resolve().parents[1] / "fleet_advisor_3d" / "fixtures"


class BattleReportTests(unittest.TestCase):
    def _load(self, name, source):
        payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
        return normalize_report(payload, source, "https://example.invalid/report")

    def test_zkillboard_roster_is_whole_report_and_items_are_split(self):
        report = self._load("offline-zkb.json", "zkillboard")
        self.assertEqual(report["summary"]["kill_count"], 3)
        self.assertEqual(report["summary"]["participant_count"], 6)
        self.assertEqual(report["participant_scope"], "battle")
        self.assertEqual(report["view_format"], "pyfa")
        pilot = next(p for p in report["participants"] if p["name"] == "Demo Pilot A")
        self.assertGreater(pilot["damage"], 0)
        self.assertEqual(pilot["fit_source"], "killmail")
        self.assertEqual(len(report["kills"][0]["items"]["destroyed"]), 1)
        self.assertEqual(len(report["kills"][0]["items"]["dropped"]), 1)

    def test_evetools_fixture_is_separate_and_incoming_victim_damage_is_labeled(self):
        report = self._load("offline-evetools.json", "evetools")
        self.assertEqual(report["summary"]["kill_count"], 2)
        victim = next(p for p in report["participants"] if p["name"] == "Demo Pilot D")
        self.assertEqual(victim["damage"], 0)
        self.assertEqual(victim["victim_damage_taken"], 450000)

    def test_only_allowed_https_hosts(self):
        with self.assertRaises(BattleReportError):
            _safe_https("http://zkillboard.com/kill/1/")
        with self.assertRaises(BattleReportError):
            _safe_https("https://example.org/report")


if __name__ == "__main__":
    unittest.main()
