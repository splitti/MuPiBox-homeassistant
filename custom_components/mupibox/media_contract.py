"""Strict shared secure media browser and provider-diagnostics contracts."""
from typing import Any
import re

PAGE_SIZE = 50
MAX_OFFSET = 1_000_000
PROVIDERS = {
    'local-library': 'Local', 'nas-library': 'NAS', 'spotify': 'Spotify',
    'tidal': 'TIDAL', 'music-assistant': 'Music Assistant', 'jellyfin': 'Jellyfin',
    'audible': 'Audible', 'sendspin': 'Sendspin', 'radio': 'Radio',
    'podcast': 'Podcast', 'ard-sounds': 'ARD Sounds', 'audiobookshelf': 'Audiobookshelf',
    'youtube-music': 'YouTube Music',
}
PROVIDER_STATES = {'connected', 'configured', 'disabled', 'not_configured', 'unavailable'}
_ID = re.compile(r'[0-9a-f]{64}\Z')


def validate_media_id(value: Any, *, root: bool = False) -> str:
    if root and value == 'root':
        return value
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError('Invalid opaque media ID')
    return value


def validate_offset(value: Any) -> int:
    if type(value) is not int or not 0 <= value <= MAX_OFFSET:
        raise ValueError('Invalid media page offset')
    return value


def normalize_media_page(raw: Any, offset: int) -> dict[str, Any]:
    validate_offset(offset)
    if not isinstance(raw, dict) or not isinstance(raw.get('items'), list) or len(raw['items']) > PAGE_SIZE or 'next_offset' not in raw:
        raise ValueError('Invalid media page')
    items = []
    seen = set()
    for item in raw['items']:
        if not isinstance(item, dict):
            raise ValueError('Invalid media item')
        uid = validate_media_id(item.get('id'))
        title, provider, kind = item.get('title'), item.get('provider'), item.get('kind')
        play, expand = item.get('can_play'), item.get('can_expand')
        if (uid in seen or not isinstance(title, str) or not title.strip() or len(title) > 1024
                or not isinstance(provider, str) or provider not in PROVIDERS
                or kind not in ('album', 'track', 'directory') or type(play) is not bool
                or type(expand) is not bool or not (play or expand)):
            raise ValueError('Invalid media metadata')
        seen.add(uid)
        items.append({'id': uid, 'title': title.strip(), 'provider': provider, 'kind': kind,
                      'can_play': play, 'can_expand': expand})
    nxt = raw['next_offset']
    if nxt is not None and (validate_offset(nxt) != offset + len(items) or not items):
        raise ValueError('Invalid next media page')
    return {'items': items, 'next_offset': nxt}


def normalize_provider_status(raw: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(raw, dict):
        raise ValueError('Invalid provider status')
    result = {}
    for provider, value in raw.items():
        if provider not in PROVIDERS or not isinstance(value, dict):
            continue
        state = value.get('state')
        if not isinstance(state, str) or state not in PROVIDER_STATES:
            continue
        result[provider] = {'state': state, **{key: value[key] for key in ('enabled', 'configured', 'connected', 'active') if type(value.get(key)) is bool}}
    return result
