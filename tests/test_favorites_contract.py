"""Test favorite validation without an installed HA distribution."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/mupibox/favorites_contract.py"
spec = importlib.util.spec_from_file_location("favorites_contract", path)
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)


class FavoritesContractTests(unittest.TestCase):
    def test_normalize(self):
        item = {"id": "a" * 64, "title": "Radio", "url": "secret"}
        self.assertEqual(contract.normalize_favorites({"favorites": [
            item, item, None, {"id": "https://example.com", "title": "Bad"},
            {"id": "b" * 64, "title": ""}
        ]}), [{"id": "a" * 64, "title": "Radio"}])

    def test_invalid_ids(self):
        for value in (None, "", "a" * 63, "a" * 64 + "/", "http://example.com", "../secret"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                contract.validate_favorite_id(value)

    def test_invalid_response(self):
        for value in (None, [], {}, {"favorites": "invalid"}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                contract.normalize_favorites(value)
