import importlib.util
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

if importlib.util.find_spec('homeassistant') is None:
    raise unittest.SkipTest('Home Assistant test environment not installed')

from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.exceptions import HomeAssistantError
from custom_components.mupibox.media_player import MuPiBoxMediaPlayer
from custom_components.mupibox.coordinator import MuPiBoxData
from custom_components.mupibox.v1_api import MuPiBoxV1Client
from custom_components.mupibox.api import MuPiBoxApiError
from custom_components.mupibox import sensor

ALBUM='a'*64
TRACK='b'*64


class SecureMediaRuntimeTests(unittest.IsolatedAsyncioTestCase):
    def entry(self, caps, scopes):
        data=MuPiBoxData(info={'capabilities':caps,'provider_status_providers':['spotify','tidal','unknown']},providers={'spotify':{'state':'configured'},'tidal':{'state':'unavailable'}})
        coordinator=SimpleNamespace(data=data,last_update_success=True,async_request_refresh=AsyncMock())
        api=SimpleNamespace(async_get_favorites=AsyncMock(return_value=[{'id':TRACK,'title':'Favorite'}]),async_browse_media_page=AsyncMock(return_value={'items':[{'id':ALBUM,'title':'Album','provider':'local-library','kind':'album','can_play':True,'can_expand':True}],'next_offset':50}),async_play_library_media=AsyncMock(),async_play_favorite=AsyncMock())
        return SimpleNamespace(data={'protocol':'ha_v1','scopes':scopes},runtime_data=SimpleNamespace(coordinator=coordinator,api=api),unique_id='box',entry_id='entry',title='Box')

    async def test_paged_browser_and_playback(self):
        entry=self.entry(['favorites','media_browser'],['read','control'])
        player=MuPiBoxMediaPlayer(entry)
        self.assertTrue(player.supported_features & MediaPlayerEntityFeature.BROWSE_MEDIA)
        root=await player.async_browse_media()
        self.assertEqual([x.media_content_id for x in root.children],['favorites','page:root:0'])
        page=await player.async_browse_media(media_content_id='page:root:0')
        self.assertEqual(page.children[0].media_content_id,f'media:root:{ALBUM}')
        self.assertTrue(page.children[0].can_play and page.children[0].can_expand)
        self.assertEqual(page.children[1].media_content_id,'page:root:50')
        await player.async_browse_media(media_content_id=f'media:root:{ALBUM}')
        entry.runtime_data.api.async_browse_media_page.assert_awaited_with(ALBUM,0)
        await player.async_play_media('music',f'media:{ALBUM}:{TRACK}')
        entry.runtime_data.api.async_play_library_media.assert_awaited_once_with(ALBUM,TRACK)
        await player.async_play_media('music',f'favorite:{TRACK}')
        entry.runtime_data.api.async_play_favorite.assert_awaited_once_with(TRACK)
        for media_id in ('https://evil', 'spotify:album:abc', 'media:root:../etc', 'page:root:50'):
            with self.assertRaises(HomeAssistantError):
                await player.async_play_media('music',media_id)
        entry.data['scopes'].remove('control')
        page=await player.async_browse_media(media_content_id='page:root:0')
        self.assertFalse(page.children[0].can_play)
        with self.assertRaises(HomeAssistantError):
            await player.async_play_media('music',f'media:root:{ALBUM}')

    async def test_older_firmware_and_provider_capabilities(self):
        entry=self.entry(['favorites'],['read','control'])
        player=MuPiBoxMediaPlayer(entry)
        root=await player.async_browse_media()
        self.assertEqual(root.children[0].media_content_id,f'favorite:{TRACK}')
        entry.runtime_data.api.async_browse_media_page.assert_not_awaited()
        result=[];await sensor.async_setup_entry(None,entry,result.extend)
        self.assertFalse(any(e.unique_id=='box_provider_tidal' for e in result))
        entry.runtime_data.coordinator.data.info['capabilities'].append('provider_status')
        result=[];await sensor.async_setup_entry(None,entry,result.extend)
        self.assertEqual({e.unique_id for e in result if e.unique_id.startswith('box_provider_')},{'box_provider_spotify','box_provider_tidal'})

    async def test_v1_api_checks_response_and_never_uses_direct_url(self):
        client=MuPiBoxV1Client(None,'localhost',8443,'','token')
        client._v1=AsyncMock(return_value={'items':[],'next_offset':None})
        await client.async_browse_media_page(ALBUM,50)
        client._v1.assert_awaited_with('GET',f'media/browse?parent={ALBUM}&offset=50')
        with self.assertRaises(ValueError):
            await client.async_browse_media_page('../etc',0)
        client._v1.return_value={'success':False}
        with self.assertRaises(MuPiBoxApiError):
            await client.async_play_library_media(ALBUM,TRACK)
        client._v1.return_value={'success':True}
        await client.async_play_library_media(ALBUM,TRACK)
        client._v1.assert_awaited_with('POST','media/play',{'id':TRACK,'parent':ALBUM},timeout=70)
