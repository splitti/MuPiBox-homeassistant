"""The network sensor of a v1 (NG) box follows the address and Wi-Fi fields of /state."""
import importlib.util
import unittest
from unittest.mock import AsyncMock

if importlib.util.find_spec('homeassistant') is None:
    raise unittest.SkipTest('Home Assistant test environment not installed')

from custom_components.mupibox.v1_api import MuPiBoxV1Client


class V1SystemRuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def system(self, device):
        client = MuPiBoxV1Client(None, 'localhost', 8443, '', 'test-token')
        client._state = AsyncMock(return_value={'device': device})
        return await client.async_get_system()

    async def test_online_with_wifi_and_address(self):
        system = await self.system({'wifi_signal_dbm': -57, 'ip_address': '192.0.2.10'})
        self.assertTrue(system['online'])
        self.assertTrue(system['wifi']['connected'])

    async def test_online_on_cable_without_wifi(self):
        system = await self.system({'wifi_signal_dbm': None, 'ip_address': '192.0.2.10'})
        self.assertTrue(system['online'])
        self.assertFalse(system['wifi']['connected'])

    async def test_online_on_wifi_without_ipv4(self):
        system = await self.system({'wifi_signal_dbm': -70, 'ip_address': None})
        self.assertTrue(system['online'])

    async def test_offline_without_address_and_wifi(self):
        for device in ({}, {'wifi_signal_dbm': None, 'ip_address': None}, {'ip_address': ''}):
            with self.subTest(device=device):
                self.assertFalse((await self.system(device))['online'])

    async def test_malformed_device_stays_empty(self):
        client = MuPiBoxV1Client(None, 'localhost', 8443, '', 'test-token')
        client._state = AsyncMock(return_value={'device': 'broken'})
        self.assertEqual(await client.async_get_system(), {})


if __name__ == '__main__':
    unittest.main()
