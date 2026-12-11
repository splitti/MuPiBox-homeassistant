import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("app_time_contract", Path(__file__).parents[1] / "custom_components/mupibox/app_time_contract.py")
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)


class AppTimeContractTest(unittest.TestCase):
    def test_exhausted(self):
        raw = dict(limit_active=True, limit_minutes=30, used_seconds_today=1800, extension_minutes=0, remaining_seconds_today=0)
        self.assertTrue(contract.normalize_app_time(raw)["exhausted"])

    def test_unlimited(self):
        raw = dict(limit_active=False, limit_minutes=0, used_seconds_today=0, extension_minutes=0, remaining_seconds_today=None)
        self.assertFalse(contract.normalize_app_time(raw)["exhausted"])
        raw["remaining_seconds_today"] = 0
        with self.assertRaises(ValueError):
            contract.normalize_app_time(raw)

    def test_invalid_values(self):
        with self.assertRaises(ValueError):
            contract.normalize_app_time({})
        for minutes in (-1, 0, 241, True):
            with self.assertRaises(ValueError):
                contract.validate_action("extend_games_today", minutes)
        contract.validate_action("extend_games_today", 15)
        contract.validate_action("reset_games_today", 0)
        with self.assertRaises(ValueError):
            contract.validate_action("reset_games_today", 15)
