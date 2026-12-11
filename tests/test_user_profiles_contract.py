import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('profiles', Path(__file__).parents[1] / 'custom_components/mupibox/user_profiles_contract.py')
profiles = importlib.util.module_from_spec(spec)
spec.loader.exec_module(profiles)


class UserProfilesContractTests(unittest.TestCase):
    def test_normalizes_and_discards_private_fields(self):
        data = profiles.normalize_profiles({'enabled': True, 'current': 'main', 'users': [{'id': 'main', 'name': ' Alex ', 'pin': 'secret'}, {'id': 'kid2', 'name': 'Alex'}]})
        self.assertEqual(data['users'][0], {'id': 'main', 'name': 'Alex'})
        self.assertEqual(profiles.profile_options(data), {'Alex · main': 'main', 'Alex · kid2': 'kid2'})
        self.assertEqual(profiles.active_profile(data, {'id': 'kid2'}), 'kid2')
        self.assertIsNone(profiles.active_profile(data, {'id': 'unknown'}))

    def test_disabled_and_invalid(self):
        self.assertEqual(profiles.normalize_profiles({'enabled': False, 'current': 'main', 'users': []}), {'enabled': False, 'current': None, 'users': []})
        for raw in [None, {'enabled': 1, 'users': []}, {'enabled': True, 'current': 'main', 'users': []}, {'enabled': False, 'users': [{'id': '../bad', 'name': 'x'}]}, {'enabled': False, 'users': [{'id': 'abc', 'name': 'x'}, {'id': 'abc', 'name': 'y'}]}]:
            with self.assertRaises(ValueError):
                profiles.normalize_profiles(raw)
