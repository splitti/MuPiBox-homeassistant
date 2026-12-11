import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location('maintenance_contract',Path(__file__).parents[1]/'custom_components/mupibox/maintenance_contract.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class MaintenanceContractTest(unittest.TestCase):
    def test_metrics_and_missing_values(self):
        self.assertEqual(m.normalize_diagnostics({'ram_total_bytes':100,'ram_used_bytes':70,'disk_total_bytes':0,'disk_used_bytes':0,'swap_total_bytes':0,'swap_used_bytes':0,'uptime_seconds':123,'load_1':.5,'secret':'key'}),{'ram_free_bytes':30,'swap_used_bytes':0,'swap_total_bytes':0,'uptime_seconds':123,'load_1':.5})
        self.assertEqual(m.normalize_diagnostics({'ram_total_bytes':10,'ram_used_bytes':11,'uptime_seconds':True,'load_1':float('inf')}),{})
    def test_jobs_do_not_expose_internal_errors(self):
        self.assertEqual(m.normalize_maintenance({'refresh_library':{'state':'failed','finished_at':'2026-12-11T12:00:00Z','error':'secret'},'restart_ui':{'state':'running'},'arbitrary':{'state':'idle'}}),{'refresh_library':{'state':'failed','finished_at':'2026-12-11T12:00:00+00:00'},'restart_ui':{'state':'running'}})
        self.assertEqual(m.normalize_maintenance({'refresh_library':{'state':'succeeded','finished_at':'2026-12-11'},'restart_ui':{'state':'unknown'}}),{})
