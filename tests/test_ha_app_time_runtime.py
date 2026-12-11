"""Exercise the shared API and entities with real Home Assistant classes.

Install Home Assistant in an isolated test environment; contract-only CI can
skip these tests rather than introducing HA as a runtime dependency.
"""
import asyncio
import importlib.util
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

if importlib.util.find_spec('homeassistant') is None:
    raise unittest.SkipTest('Home Assistant test environment not installed')

from custom_components.mupibox import sensor, binary_sensor, button
from custom_components.mupibox.api import MuPiBoxApiError, MuPiBoxAuthenticationError
from custom_components.mupibox.app_time_contract import normalize_app_time
from custom_components.mupibox.coordinator import MuPiBoxData
from custom_components.mupibox.v1_api import MuPiBoxV1Client


RAW = dict(limit_active=True, limit_minutes=30, extension_minutes=0, used_seconds_today=1200, remaining_seconds_today=600)


class AppTimeRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def entry(self, generation, capabilities, scopes, raw=RAW):
        state = MuPiBoxData(info={'generation': generation, 'capabilities': capabilities}, parental_app_time=normalize_app_time(raw) if raw else {})
        coordinator = SimpleNamespace(data=state, last_update_success=True, async_request_refresh=AsyncMock())
        api = SimpleNamespace(async_parental_app_time_action=AsyncMock())
        return SimpleNamespace(data={'protocol': 'ha_v1', 'scopes': scopes}, runtime_data=SimpleNamespace(coordinator=coordinator, api=api), unique_id='test-box', entry_id='test-entry', title='Box')

    async def entities(self, module, entry):
        result = []
        await module.async_setup_entry(None, entry, result.extend)
        return [e for e in result if '_app_time_' in e.unique_id]

    async def test_generation_and_permissions(self):
        for generation in ('classic', 'ng'):
            with self.subTest(generation=generation):
                entry = self.entry(generation, ['parental_app_time'], ['read', 'control'])
                self.assertEqual(len(await self.entities(sensor, entry)), 4)
                self.assertEqual(len(await self.entities(binary_sensor, entry)), 2)
                self.assertEqual(await self.entities(button, entry), [])
                entry.data['scopes'].append('parental_control')
                controls = await self.entities(button, entry)
                self.assertEqual(len(controls), 3)
                for control, minutes in zip(controls, (15, 30, 0), strict=True):
                    self.assertTrue(control.available)
                    await control.async_press()
                    entry.runtime_data.api.async_parental_app_time_action.assert_awaited_with('extend_games_today' if minutes else 'reset_games_today', minutes)
                self.assertEqual(entry.runtime_data.coordinator.async_request_refresh.await_count, 3)
                entry.runtime_data.coordinator.data.parental_app_time = {}
                self.assertTrue(all(not control.available for control in controls))

    async def test_old_firmware_and_unlimited(self):
        old = self.entry('classic', [], ['read', 'control'], None)
        for module in (sensor, binary_sensor, button):
            self.assertEqual(await self.entities(module, old), [])
        unlimited = self.entry('ng', ['parental_app_time'], ['read', 'control'], dict(RAW, limit_active=False, limit_minutes=0, remaining_seconds_today=None))
        values = {e.unique_id: e.native_value for e in await self.entities(sensor, unlimited)}
        self.assertIsNone(values['test-box_app_time_remaining_seconds_today'])
        states = {e.unique_id: e.is_on for e in await self.entities(binary_sensor, unlimited)}
        self.assertFalse(states['test-box_app_time_exhausted'])

    async def test_api_cache_and_action_refresh(self):
        client = MuPiBoxV1Client(None, 'localhost', 8443, '', 'test-token')
        client._v1 = AsyncMock(side_effect=[{'parental_app_time': RAW}, {}, {'parental_app_time': dict(RAW, extension_minutes=15, remaining_seconds_today=1500)}])
        first, second = await asyncio.gather(client.async_get_parental_app_time(), client.async_get_parental_app_time())
        self.assertEqual(first, second)
        self.assertEqual(client._v1.await_count, 1)
        await client.async_parental_app_time_action('extend_games_today', 15)
        client._v1.assert_awaited_with('POST', 'parental/app-time/action', {'action': 'extend_games_today', 'minutes': 15})
        self.assertEqual((await client.async_get_parental_app_time())['remaining_seconds_today'], 1500)
        with self.assertRaises(ValueError):
            await client.async_parental_app_time_action('reset_games_today', 15)
        self.assertEqual(client._v1.await_count, 3)

    async def test_action_error_does_not_fake_success(self):
        client = MuPiBoxV1Client(None, 'localhost', 8443, '', 'test-token')
        client._v1 = AsyncMock(side_effect=MuPiBoxAuthenticationError('insufficient_scope', status=403))
        with self.assertRaises(MuPiBoxApiError):
            await client.async_parental_app_time_action('extend_games_today', 15)
        self.assertIsNone(client._state_cache)
