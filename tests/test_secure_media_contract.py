import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('media_contract', Path(__file__).parents[1] / 'custom_components/mupibox/media_contract.py')
media = importlib.util.module_from_spec(spec)
spec.loader.exec_module(media)


class SecureMediaContractTests(unittest.TestCase):
    def test_strict_page_and_secret_filtering(self):
        item = {'id': 'a' * 64, 'title': 'Album', 'provider': 'local-library', 'kind': 'album', 'can_play': True, 'can_expand': True, 'path': '/secret', 'token': 'secret'}
        page = media.normalize_media_page({'items': [item], 'next_offset': 51}, 50)
        self.assertEqual(len(page['items']), 1)
        self.assertNotIn('path', page['items'][0])
        self.assertNotIn('token', page['items'][0])
        for invalid in [dict(item, id='../etc'), dict(item, can_play=1), dict(item, provider='unknown'), dict(item, title=''), dict(item, can_play=False, can_expand=False)]:
            with self.assertRaises(ValueError):
                media.normalize_media_page({'items': [invalid], 'next_offset': None}, 0)
        for value in (0, True, 2):
            with self.assertRaises(ValueError):
                media.normalize_media_page({'items': [item], 'next_offset': value}, 0)
        with self.assertRaises(ValueError):
            media.normalize_media_page({'items': [item, item], 'next_offset': None}, 0)

    def test_provider_status_no_fabricated_values_or_secrets(self):
        raw = {'tidal': {'state': 'configured', 'configured': True, 'error': 'token123', 'login': {'code': 'secret'}}, 'spotify': {'state': 'unavailable', 'connected': 'false'}, 'jellyfin': {'state': 'invalid'}, 'unknown': {'state': 'connected'}}
        self.assertEqual(media.normalize_provider_status(raw), {'tidal': {'state': 'configured', 'configured': True}, 'spotify': {'state': 'unavailable'}})
