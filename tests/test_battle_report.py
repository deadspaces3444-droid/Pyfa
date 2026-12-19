import json
from pathlib import Path
import unittest
from unittest.mock import patch

from fleet_advisor_3d.zkillboard import BattleReportError, _evetools_kills, _safe_https, load_report, normalize_report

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

    def test_evetools_composition_flattens_all_related_killmails_and_deduplicates(self):
        composition = {"id": "abcdef0123456789abcdef01", "relateds": [
            {"kms": [{"id": 101}, {"id": 102}]},
            {"kms": [{"id": 102}, {"id": 103}]},
        ]}
        self.assertEqual([k["id"] for k in _evetools_kills(composition)], [101, 102, 103])

    @patch("fleet_advisor_3d.zkillboard._fetch")
    def test_evetools_report_loader_fetches_full_killmails_and_resolves_names(self, fetch):
        report_id = "abcdef0123456789abcdef01"
        compact = {
            "id": 7001, "hash": "a" * 40, "system": 30000142, "time": 1800000000,
            "totalValue": 1000,
            "victim": {"char": 901, "corp": 902, "ally": 903, "ship": 904, "dmg": 42000},
            "attackers": [{"char": 905, "corp": 906, "ally": 907, "ship": 908, "weap": 909, "dmg": 42000}],
        }
        composition = {"id": report_id, "teams": [["ally:903"], ["ally:907"]], "relateds": [{"kms": [compact]}]}
        full = {
            "killmail_id": 7001,
            "victim": {"character_id": 901, "corporation_id": 902, "alliance_id": 903,
                       "ship_type_id": 904, "damage_taken": 42000,
                       "items": [{"item_type_id": 910, "quantity_destroyed": 1, "quantity_dropped": 2}]},
            "attackers": [{"character_id": 905, "corporation_id": 906, "alliance_id": 907,
                           "ship_type_id": 908, "weapon_type_id": 909,
                           "damage_done": 42000, "final_blow": True}],
        }
        id_names = {901: "Victim", 902: "Victim Corp", 903: "Victim Alliance", 904: "Victim Ship",
                    905: "Attacker", 906: "Attacker Corp", 907: "Attacker Alliance", 908: "Attacker Ship",
                    909: "Weapon", 910: "Dropped Item"}
        def fake_fetch(url, body=None, timeout=25):
            if "/newapi/br/composition/" in url:
                return composition
            if "/killmails/7001/" in url:
                return full
            if "/universe/names/" in url:
                return [{"id": item_id, "name": id_names[item_id]} for item_id in body if item_id in id_names]
            raise AssertionError("Unexpected endpoint: " + url)
        fetch.side_effect = fake_fetch

        report = load_report("https://br.evetools.org/br/" + report_id)
        self.assertEqual(report["source"], "evetools")
        self.assertEqual(report["summary"]["kill_count"], 1)
        self.assertEqual(report["summary"]["participant_count"], 2)
        self.assertEqual(report["participants"][0]["fit_source"], "killmail")
        self.assertEqual(report["kills"][0]["items"]["destroyed"][0]["name"], "Dropped Item")
        self.assertEqual(report["kills"][0]["items"]["dropped"][0]["qty"], 2)
        self.assertTrue(any("/newapi/br/composition/" in call.args[0] for call in fetch.call_args_list))

    def test_only_allowed_https_hosts(self):
        with self.assertRaises(BattleReportError):
            _safe_https("http://zkillboard.com/kill/1/")
        with self.assertRaises(BattleReportError):
            _safe_https("https://example.org/report")


if __name__ == "__main__":
    unittest.main()
