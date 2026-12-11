import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('pairing_contract', Path(__file__).parents[1] / 'custom_components/mupibox/pairing_contract.py')
contract = importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)


class PairingContractTests(unittest.TestCase):
    def test_denied_optional_initial_permission_is_not_granted(self):
        wanted = ['read', 'control', 'parental_control']
        self.assertEqual(contract.granted_scopes(['read', 'control'], wanted, exact=False), ['read', 'control'])
        self.assertIsNone(contract.granted_scopes(['read', 'control'], wanted, exact=True))

    def test_renewal_never_accepts_extra_permissions(self):
        wanted = ['read', 'control']
        for bad in [['read', 'control', 'parental_control'], ['read'], ['read', 'control', 'read'], ['read', {}], None, 'read,control']:
            self.assertIsNone(contract.granted_scopes(bad, wanted, exact=True))
        self.assertEqual(contract.granted_scopes(wanted, wanted, exact=True), wanted)
