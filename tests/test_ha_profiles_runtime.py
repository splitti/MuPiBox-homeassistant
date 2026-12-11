import importlib.util
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

if importlib.util.find_spec('homeassistant') is None:
    raise unittest.SkipTest('Home Assistant test environment not installed')

from custom_components.mupibox import sensor, select, number
from custom_components.mupibox.app_time_contract import WEEKDAYS
from custom_components.mupibox.coordinator import MuPiBoxData
from custom_components.mupibox.v1_api import MuPiBoxV1Client
from custom_components.mupibox.api import MuPiBoxApiError


class ProfilesRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def entry(self, caps, scopes):
        data = MuPiBoxData(info={'capabilities': caps}, user_profiles={'enabled': True, 'current': 'main', 'users': [{'id': 'main', 'name': 'Alex'}, {'id': 'kid2', 'name': 'Alex'}]}, active_profile_id='main', app_time_settings={d: 30 for d in WEEKDAYS})
        coordinator = SimpleNamespace(data=data, last_update_success=True, async_request_refresh=AsyncMock(), async_refresh_profiles=AsyncMock())
        api = SimpleNamespace(async_select_user_profile=AsyncMock(), async_set_app_time_limit=AsyncMock())
        return SimpleNamespace(data={'protocol': 'ha_v1', 'scopes': scopes}, runtime_data=SimpleNamespace(coordinator=coordinator, api=api), unique_id='box', entry_id='entry', title='Box')

    async def entities(self, module, entry):
        result = []
        await module.async_setup_entry(None, entry, result.extend)
        return result

    async def test_old_firmware_is_read_only(self):
        entry = self.entry(['users'], ['read', 'control', 'parental_control'])
        self.assertEqual(len(await self.entities(select, entry)), 1)
        self.assertEqual(await self.entities(number, entry), [])
        profile = next(e for e in await self.entities(sensor, entry) if e.unique_id == 'box_active_user_profile')
        self.assertEqual(profile.native_value, 'Alex')
        entry.runtime_data.coordinator.data.user_profiles = {}
        self.assertFalse(profile.available)

    async def test_parent_capabilities_and_controls(self):
        entry = self.entry(['users', 'users_select', 'parental_app_time_settings'], ['read', 'control'])
        self.assertEqual(len(await self.entities(select, entry)), 1)
        self.assertEqual(await self.entities(number, entry), [])
        entry.data['scopes'].append('parental_control')
        self.assertEqual(len(await self.entities(select, entry)), 1)
        self.assertEqual(await self.entities(number, entry), [])
        entry.data['scopes'].extend(['parental_settings', 'user_profile_control'])
        profile = next(e for e in await self.entities(select, entry) if e.unique_id == 'box_user_profile')
        self.assertEqual(profile.current_option, 'Alex · main')
        await profile.async_select_option('Alex · main')
        entry.runtime_data.api.async_select_user_profile.assert_not_awaited()
        await profile.async_select_option('Alex · kid2')
        entry.runtime_data.api.async_select_user_profile.assert_awaited_once_with('kid2')
        entry.runtime_data.coordinator.async_refresh_profiles.assert_awaited_once()
        numbers = await self.entities(number, entry)
        self.assertEqual(len(numbers), 7)
        await numbers[0].async_set_native_value(45.0)
        entry.runtime_data.api.async_set_app_time_limit.assert_awaited_once_with('mon', 45)
        for bad in (True, float('nan'), float('inf'), -1, 1441, 3.5):
            with self.assertRaises(ValueError):
                await numbers[0].async_set_native_value(bad)
        entry.data['scopes'].remove('parental_settings')
        entry.data['scopes'].remove('user_profile_control')
        self.assertFalse(profile.available)
        self.assertFalse(numbers[0].available)
        with self.assertRaises(ValueError):
            await profile.async_select_option('Alex · kid2')

    async def test_api_uses_ids_and_checks_success(self):
        client = MuPiBoxV1Client(None, 'localhost', 8443, '', 'test')
        client._v1 = AsyncMock(return_value={'success': True})
        await client.async_select_user_profile('kid2')
        client._v1.assert_awaited_with('POST', 'users/select', {'user_id': 'kid2'}, timeout=70)
        await client.async_set_app_time_limit('sun', 0)
        client._v1.assert_awaited_with('POST', 'parental/app-time/settings', {'weekday': 'sun', 'minutes': 0})
        client._v1.return_value = {'success': False}
        with self.assertRaises(MuPiBoxApiError):
            await client.async_set_app_time_limit('sun', 15)
