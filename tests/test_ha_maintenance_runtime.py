import importlib.util
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock
if importlib.util.find_spec('homeassistant') is None:
    raise unittest.SkipTest('Home Assistant test environment not installed')
from custom_components.mupibox import button, sensor
from custom_components.mupibox.coordinator import MuPiBoxData
from custom_components.mupibox.v1_api import MuPiBoxV1Client
from custom_components.mupibox.api import MuPiBoxApiError

class MaintenanceRuntimeTest(unittest.IsolatedAsyncioTestCase):
    def entry(self,caps,scopes):
        data=MuPiBoxData(info={'capabilities':caps},maintenance={'refresh_library':{'state':'idle'},'restart_ui':{'state':'idle'}},diagnostics={'ram_free_bytes':1024})
        coordinator=SimpleNamespace(data=data,last_update_success=True,async_request_refresh=AsyncMock())
        api=SimpleNamespace(async_maintenance=AsyncMock())
        return SimpleNamespace(data={'protocol':'ha_v1','scopes':scopes},runtime_data=SimpleNamespace(coordinator=coordinator,api=api),unique_id='box',entry_id='entry',title='Box')
    async def test_only_explicit_capabilities_and_scopes(self):
        entry=self.entry(['system_diagnostics','library_refresh','ui_restart'],['read','control','library_refresh'])
        entities=[];await button.async_setup_entry(None,entry,entities.extend)
        self.assertEqual([x.unique_id for x in entities],['box_rescan_library'])
        self.assertTrue(entities[0].available)
        await entities[0].async_press();entry.runtime_data.api.async_maintenance.assert_awaited_once_with('refresh_library')
        entry.runtime_data.coordinator.data.maintenance['restart_ui']={'state':'running'}
        self.assertFalse(entities[0].available)
        values=[];await sensor.async_setup_entry(None,entry,values.extend)
        ram=next(x for x in values if x.unique_id=='box_ram_free_bytes');self.assertEqual(ram.native_value,1024);self.assertTrue(ram.available)
        swap=next(x for x in values if x.unique_id=='box_swap_used_bytes');self.assertFalse(swap.available)
        entry.runtime_data.coordinator.data.info['capabilities']=[]
        entities=[];await button.async_setup_entry(None,entry,entities.extend);self.assertEqual(entities,[])
        values=[];await sensor.async_setup_entry(None,entry,values.extend);self.assertFalse(any(x.unique_id=='box_ram_free_bytes' for x in values))
    async def test_api_acceptance_and_no_arbitrary_actions(self):
        client=MuPiBoxV1Client(None,'localhost',8443,'','token');client._v1=AsyncMock(return_value={'success':True,'accepted':True})
        await client.async_maintenance('refresh_library');client._v1.assert_awaited_once_with('POST','maintenance',{'action':'refresh_library'})
        with self.assertRaises(ValueError):await client.async_maintenance('reboot')
        client._v1.return_value={'success':True}
        with self.assertRaises(MuPiBoxApiError):await client.async_maintenance('restart_ui')
