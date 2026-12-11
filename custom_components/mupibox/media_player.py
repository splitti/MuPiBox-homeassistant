"""Unified media player entity for MuPiBox-NG."""

from __future__ import annotations

from typing import Any

from homeassistant.components.media_player import (
    BrowseMedia,
    MediaClass,
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import MuPiBoxConfigEntry
from .entity import MuPiBoxEntity, box_call
from .media_contract import PROVIDERS, validate_media_id, validate_offset


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MuPiBoxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the single logical MuPiBox media player."""
    async_add_entities([MuPiBoxMediaPlayer(entry)])


class MuPiBoxMediaPlayer(MuPiBoxEntity, MediaPlayerEntity):
    """Expose the box as one player independent of the active provider."""

    _attr_name = "Player"
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_media_image_remotely_accessible = False
    _attr_supported_features = (
        MediaPlayerEntityFeature.PLAY
        | MediaPlayerEntityFeature.PAUSE
        | MediaPlayerEntityFeature.STOP
        | MediaPlayerEntityFeature.NEXT_TRACK
        | MediaPlayerEntityFeature.PREVIOUS_TRACK
        | MediaPlayerEntityFeature.SEEK
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.PLAY_MEDIA
        | MediaPlayerEntityFeature.BROWSE_MEDIA
    )

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        if self.entry.data.get("protocol") != "ha_v1":
            return self._attr_supported_features
        caps = self.coordinator.data.info.get("capabilities", []) if self.coordinator.data else []
        mapping = {
            "play": MediaPlayerEntityFeature.PLAY,
            "pause": MediaPlayerEntityFeature.PAUSE,
            "stop": MediaPlayerEntityFeature.STOP,
            "next": MediaPlayerEntityFeature.NEXT_TRACK,
            "previous": MediaPlayerEntityFeature.PREVIOUS_TRACK,
            "seek": MediaPlayerEntityFeature.SEEK,
            "set_volume": MediaPlayerEntityFeature.VOLUME_SET,
            "favorites": MediaPlayerEntityFeature.BROWSE_MEDIA | MediaPlayerEntityFeature.PLAY_MEDIA,
            "media_browser": MediaPlayerEntityFeature.BROWSE_MEDIA | MediaPlayerEntityFeature.PLAY_MEDIA,
        }
        flags = MediaPlayerEntityFeature(0)
        for capability, feature in mapping.items():
            if capability in caps:
                flags |= feature
        return flags

    def __init__(self, entry: MuPiBoxConfigEntry) -> None:
        # Keep the existing local_player unique-id suffix so existing dashboards
        # and automations retain their entity registry entry after the merge.
        super().__init__(entry, "local_player")

    @property
    def _status(self) -> dict[str, Any]:
        return self.coordinator.data.status

    @property
    def _spotify(self) -> dict[str, Any]:
        return self.coordinator.data.spotify

    @property
    def _spotify_active(self) -> bool:
        data = self._spotify
        return bool(
            data.get("connected")
            and (data.get("playing") or data.get("paused") or data.get("buffering"))
        )

    def _current_track(self) -> dict[str, Any] | None:
        queue = self._status.get("queue")
        index = self._status.get("index", -1)
        if not isinstance(queue, list) or not isinstance(index, int):
            return None
        if index < 0 or index >= len(queue):
            return None
        track = queue[index]
        return track if isinstance(track, dict) else None

    @property
    def state(self) -> MediaPlayerState:
        if self._spotify_active:
            if self._spotify.get("buffering"):
                return MediaPlayerState.BUFFERING
            if self._spotify.get("playing"):
                return MediaPlayerState.PLAYING
            if self._spotify.get("paused"):
                return MediaPlayerState.PAUSED
            return MediaPlayerState.IDLE
        return {
            "playing": MediaPlayerState.PLAYING,
            "buffering": MediaPlayerState.BUFFERING,
            "paused": MediaPlayerState.PAUSED,
            "stopped": MediaPlayerState.IDLE,
            "error": MediaPlayerState.IDLE,
        }.get(str(self._status.get("state", "")), MediaPlayerState.IDLE)

    @property
    def media_title(self) -> str | None:
        if self._spotify_active:
            track = self._spotify.get("track")
            return str(track.get("name")) if isinstance(track, dict) and track.get("name") else None
        track = self._current_track()
        return str(track.get("title")) if track and track.get("title") else None

    @property
    def media_artist(self) -> str | None:
        if self._spotify_active:
            track = self._spotify.get("track")
            artists = track.get("artists") if isinstance(track, dict) else None
            if isinstance(artists, list):
                return ", ".join(str(item) for item in artists)
            return None
        track = self._current_track()
        if not track:
            return None
        value = track.get("artist") or track.get("subtitle")
        return str(value) if value else None

    @property
    def media_album_name(self) -> str | None:
        if self._spotify_active:
            track = self._spotify.get("track")
            return str(track.get("album")) if isinstance(track, dict) and track.get("album") else None
        folder = self._status.get("folder")
        return str(folder) if folder else None

    @property
    def media_content_id(self) -> str | None:
        if self._spotify_active:
            track = self._spotify.get("track")
            return str(track.get("uri")) if isinstance(track, dict) and track.get("uri") else None
        track = self._current_track()
        return str(track.get("id")) if track and track.get("id") else None

    @property
    def media_content_type(self) -> str:
        return MediaType.MUSIC

    @property
    def media_duration(self) -> float | None:
        if self._spotify_active:
            track = self._spotify.get("track")
            value = track.get("duration_ms") if isinstance(track, dict) else None
            return float(value) / 1000 if isinstance(value, (int, float)) and value > 0 else None
        value = self._status.get("duration")
        return float(value) if isinstance(value, (int, float)) and value > 0 else None

    @property
    def media_position(self) -> float | None:
        if self._spotify_active:
            track = self._spotify.get("track")
            value = track.get("position_ms") if isinstance(track, dict) else None
            return float(value) / 1000 if isinstance(value, (int, float)) and value >= 0 else None
        value = self._status.get("position")
        return float(value) if isinstance(value, (int, float)) and value >= 0 else None

    @property
    def media_position_updated_at(self):
        if self.state is MediaPlayerState.PLAYING:
            return dt_util.utcnow()
        return None

    @property
    def media_image_url(self) -> str | None:
        if self._spotify_active:
            track = self._spotify.get("track")
            if isinstance(track, dict) and track.get("cover"):
                return str(track["cover"])
            return None
        return self.api.absolute_url(self._status.get("cover"))

    @property
    def volume_level(self) -> float | None:
        # MuPiBox-NG synchronizes all playback backends to one box volume.
        volume = self._status.get("volume")
        maximum = self._status.get("max_volume")
        if isinstance(volume, (int, float)) and isinstance(maximum, (int, float)) and maximum > 0:
            return max(0.0, min(1.0, float(volume) / float(maximum)))
        if self._spotify_active:
            volume = self._spotify.get("volume")
            maximum = self._spotify.get("volume_steps")
            if isinstance(volume, (int, float)) and isinstance(maximum, (int, float)) and maximum > 0:
                return max(0.0, min(1.0, float(volume) / float(maximum)))
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        provider = "spotify" if self._spotify_active else "local"
        if provider == "local":
            track = self._current_track()
            if track and track.get("provider"):
                provider = str(track["provider"])
        return {
            "active_provider": provider,
            "spotify_connected": bool(self._spotify.get("connected")),
        }

    async def _refresh(self) -> None:
        await self.coordinator.async_request_refresh()

    async def _local_command(self, action: str, **kwargs: Any) -> None:
        await box_call(self.api.async_command(action, **kwargs))
        await self._refresh()

    async def _spotify_command(self, action: str, value: int | None = None) -> None:
        await box_call(self.api.async_spotify_command(action, value))
        await self._refresh()

    async def async_media_play(self) -> None:
        if self._spotify_active:
            await self._spotify_command("resume")
        else:
            await self._local_command("play")

    async def async_media_pause(self) -> None:
        if self._spotify_active:
            await self._spotify_command("pause")
        else:
            await self._local_command("pause")

    async def async_media_stop(self) -> None:
        if self._spotify_active:
            await self._spotify_command("pause")
        else:
            await self._local_command("stop")

    async def async_media_next_track(self) -> None:
        if self._spotify_active:
            await self._spotify_command("next")
        else:
            await self._local_command("next")

    async def async_media_previous_track(self) -> None:
        if self._spotify_active:
            await self._spotify_command("previous")
        else:
            await self._local_command("previous")

    async def async_media_seek(self, position: float) -> None:
        if self._spotify_active:
            await self._spotify_command("seek", round(max(0.0, position) * 1000))
        else:
            await self._local_command("seek", value=float(position))

    async def async_set_volume_level(self, volume: float) -> None:
        maximum = self._status.get("max_volume")
        if not isinstance(maximum, (int, float)) or maximum <= 0:
            maximum = 100
        value = round(max(0.0, min(1.0, volume)) * float(maximum))
        if self._spotify_active:
            await self._spotify_command("volume", value)
        else:
            await self._local_command("volume", value=value)

    def _find_folder(self, folder_id: str) -> dict[str, Any] | None:
        for folder in self.coordinator.data.library:
            if str(folder.get("id")) == folder_id:
                return folder
        return None

    async def async_play_media(
        self,
        media_type: str,
        media_id: str,
        **kwargs: Any,
    ) -> None:
        del media_type, kwargs
        if self.entry.data.get("protocol") == "ha_v1":
            if "control" not in self.entry.data.get("scopes", []):
                raise HomeAssistantError("MuPiBox control permission required")
            if media_id.startswith("favorite:") and self._has_favorites:
                await box_call(self.api.async_play_favorite(media_id.removeprefix("favorite:")))
            elif media_id.startswith("media:") and self._has_media_browser:
                try:
                    _, parent, item = media_id.split(":")
                    validate_media_id(parent, root=True)
                    validate_media_id(item)
                except ValueError as error:
                    raise HomeAssistantError("Invalid MuPiBox media identifier") from error
                await box_call(self.api.async_play_library_media(parent, item))
            else:
                raise HomeAssistantError("Only media offered by this MuPiBox can be played")
            await self._refresh()
            return
        if media_id.startswith("spotify:"):
            await box_call(self.api.async_spotify_command("play", uri=media_id))
            await self._refresh()
            return
        if media_id.startswith("folder:"):
            await self._local_command("folder", folder_id=media_id.removeprefix("folder:"))
            return
        if media_id.startswith("track:"):
            body = media_id.removeprefix("track:")
            try:
                folder_id, index_text = body.rsplit(":", 1)
                index = int(index_text)
            except (ValueError, TypeError) as err:
                raise HomeAssistantError("Invalid MuPiBox track identifier") from err
            await self._local_command("resume", folder_id=folder_id, item_index=index)
            return
        if self._find_folder(media_id):
            await self._local_command("folder", folder_id=media_id)
            return
        raise HomeAssistantError(f"Unknown MuPiBox media id: {media_id}")

    @property
    def _has_favorites(self) -> bool:
        return bool(self.coordinator.data and "favorites" in
                    self.coordinator.data.info.get("capabilities", []))

    @property
    def _has_media_browser(self) -> bool:
        return bool(self.coordinator.data and "media_browser" in self.coordinator.data.info.get("capabilities", []))

    @staticmethod
    def _directory(media_id: str, title: str, children: list[BrowseMedia] | None = None) -> BrowseMedia:
        return BrowseMedia(media_class=MediaClass.DIRECTORY, media_content_id=media_id,
                           media_content_type=MediaType.MUSIC, title=title, can_play=False,
                           can_expand=True, children=children)

    async def _browse_secure_page(self, content_id: str) -> BrowseMedia:
        try:
            if content_id.startswith("page:"):
                _, parent, offset_text = content_id.split(":")
                offset = validate_offset(int(offset_text))
            elif content_id.startswith("media:"):
                _, ancestor, parent = content_id.split(":")
                validate_media_id(ancestor, root=True)
                validate_media_id(parent)
                offset = 0
            else:
                raise ValueError("Invalid browse ID")
            validate_media_id(parent, root=True)
        except ValueError as error:
            raise HomeAssistantError("Invalid MuPiBox browse identifier") from error
        page = await box_call(self.api.async_browse_media_page(parent, offset))
        control = "control" in self.entry.data.get("scopes", [])
        children = [BrowseMedia(media_class={"album": MediaClass.ALBUM, "track": MediaClass.TRACK, "directory": MediaClass.DIRECTORY}[item["kind"]],
                               media_content_id=f"media:{parent}:{item['id']}", media_content_type=MediaType.MUSIC,
                               title=f"{item['title']} · {PROVIDERS[item['provider']]}",
                               can_play=control and item["can_play"], can_expand=item["can_expand"])
                    for item in page["items"]]
        if page["next_offset"] is not None:
            children.append(self._directory(f"page:{parent}:{page['next_offset']}", "Next page"))
        return self._directory(content_id, "MuPiBox media", children)

    async def async_browse_media(
        self,
        media_content_type: str | None = None,
        media_content_id: str | None = None,
    ) -> BrowseMedia:
        del media_content_type
        if self.entry.data.get("protocol") == "ha_v1":
            if self._has_media_browser:
                if media_content_id in (None, "", "root"):
                    if not self._has_favorites:
                        return await self._browse_secure_page("page:root:0")
                    return self._directory("root", "MuPiBox", [self._directory("favorites", "Favorites"), self._directory("page:root:0", "Media library")])
                if media_content_id.startswith(("page:", "media:")):
                    return await self._browse_secure_page(media_content_id)
            if not self._has_favorites or media_content_id not in (None, "", "root", "favorites"):
                raise HomeAssistantError("MuPiBox media unavailable")
            items = await box_call(self.api.async_get_favorites())
            return BrowseMedia(
                media_class=MediaClass.DIRECTORY,
                media_content_id="favorites" if self._has_media_browser else "root",
                media_content_type=MediaType.MUSIC,
                title="MuPiBox Favorites",
                can_play=False,
                can_expand=True,
                children=[
                    BrowseMedia(media_class=MediaClass.TRACK,
                                media_content_id="favorite:" + item["id"],
                                media_content_type=MediaType.MUSIC,
                                title=item["title"], can_play="control" in self.entry.data.get("scopes", []), can_expand=False)
                    for item in items
                ],
            )
        if media_content_id in (None, "", "root"):
            children = []
            for folder in self.coordinator.data.library:
                folder_id = str(folder.get("id", ""))
                if not folder_id:
                    continue
                children.append(
                    BrowseMedia(
                        media_class=MediaClass.ALBUM,
                        media_content_id=f"folder:{folder_id}",
                        media_content_type=MediaType.MUSIC,
                        title=str(folder.get("name") or folder.get("relative") or folder_id),
                        can_play=True,
                        can_expand=True,
                        thumbnail=self.api.absolute_url(folder.get("cover")),
                    )
                )
            return BrowseMedia(
                media_class=MediaClass.DIRECTORY,
                media_content_id="root",
                media_content_type=MediaType.MUSIC,
                title="MuPiBox library",
                can_play=False,
                can_expand=True,
                children=children,
            )

        if media_content_id.startswith("folder:"):
            folder_id = media_content_id.removeprefix("folder:")
            folder = self._find_folder(folder_id)
            if folder is None:
                raise HomeAssistantError("MuPiBox folder is no longer available")
            tracks = folder.get("tracks") or []
            children = [
                BrowseMedia(
                    media_class=MediaClass.TRACK,
                    media_content_id=f"track:{folder_id}:{index}",
                    media_content_type=MediaType.MUSIC,
                    title=str(track.get("title") or f"Track {index + 1}"),
                    can_play=True,
                    can_expand=False,
                    thumbnail=self.api.absolute_url(folder.get("cover")),
                )
                for index, track in enumerate(tracks)
                if isinstance(track, dict)
            ]
            return BrowseMedia(
                media_class=MediaClass.ALBUM,
                media_content_id=media_content_id,
                media_content_type=MediaType.MUSIC,
                title=str(folder.get("name") or folder_id),
                can_play=True,
                can_expand=True,
                children=children,
                thumbnail=self.api.absolute_url(folder.get("cover")),
            )

        raise HomeAssistantError(f"Unknown MuPiBox browse id: {media_content_id}")
