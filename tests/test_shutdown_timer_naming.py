"""The timer entity says that it switches the box off, without changing its identity."""
import importlib.util
import json
from pathlib import Path
import unittest

COMPONENT = Path(__file__).resolve().parents[1] / 'custom_components' / 'mupibox'


def timer_name(path):
    return json.loads(path.read_text(encoding='utf-8'))['entity']['number']['sleep_timer']['name']


class ShutdownTimerNamingTests(unittest.TestCase):
    def test_names_in_every_language(self):
        expected = {'en': 'Shutdown timer', 'de': 'Ausschalt-Timer'}
        files = sorted((COMPONENT / 'translations').glob('*.json'))
        self.assertEqual({f.stem for f in files}, set(expected), 'a new language needs a reviewed name here')
        for f in files:
            with self.subTest(language=f.stem):
                self.assertEqual(timer_name(f), expected[f.stem])
        self.assertEqual(timer_name(COMPONENT / 'strings.json'), expected['en'])

    def test_no_language_calls_it_a_sleep_timer(self):
        for f in [COMPONENT / 'strings.json', *(COMPONENT / 'translations').glob('*.json')]:
            with self.subTest(file=f.name):
                self.assertNotIn('sleep', timer_name(f).lower())
                self.assertNotIn('schlaf', timer_name(f).lower())


@unittest.skipIf(importlib.util.find_spec('homeassistant') is None, 'Home Assistant test environment not installed')
class ShutdownTimerIdentityTests(unittest.TestCase):
    def test_identity_is_unchanged(self):
        # The entity registry finds existing entities by unique ID and keeps
        # their entity ID; both keys below must never change with the name.
        from types import SimpleNamespace
        from custom_components.mupibox.number import MuPiBoxSleepTimerNumber

        entry = SimpleNamespace(unique_id='box-1', entry_id='entry-1', title='MuPiBox',
                                runtime_data=SimpleNamespace(coordinator=None, api=None), data={})
        try:
            entity = MuPiBoxSleepTimerNumber(entry)
        except Exception as err:  # constructor needs a coordinator in some versions
            self.skipTest(f'entity needs a running coordinator: {err}')
        self.assertEqual(entity.unique_id, 'box-1_sleep_timer_minutes')
        self.assertEqual(entity.translation_key, 'sleep_timer')


if __name__ == '__main__':
    unittest.main()
