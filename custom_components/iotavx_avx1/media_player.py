"""Media Player platform for the IOTAVX AVX1."""

from __future__ import annotations

import logging

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import (
    CMD_MUTE_OFF,
    CMD_MUTE_ON,
    CMD_POWER_OFF,
    CMD_POWER_ON,
    CMD_VOLUME_DOWN,
    CMD_VOLUME_SET,
    CMD_VOLUME_UP,
    SOUND_MODE_MAP,
    SOURCE_MAP,
)
from .coordinator import IOTAVXAVX1Coordinator
from .entity import IOTAVXAVX1Entity

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IOTAVXAVX1Coordinator = entry.runtime_data.coordinator
    async_add_entities([IOTAVXAVX1MediaPlayer(coordinator, entry)])


class IOTAVXAVX1MediaPlayer(IOTAVXAVX1Entity, MediaPlayerEntity):
    """Media player entity for the AVX1."""

    _attr_device_class = MediaPlayerDeviceClass.RECEIVER
    _attr_name = None
    _attr_supported_features = (
        MediaPlayerEntityFeature.TURN_ON
        | MediaPlayerEntityFeature.TURN_OFF
        | MediaPlayerEntityFeature.VOLUME_SET
        | MediaPlayerEntityFeature.VOLUME_STEP
        | MediaPlayerEntityFeature.VOLUME_MUTE
        | MediaPlayerEntityFeature.SELECT_SOURCE
        | MediaPlayerEntityFeature.SELECT_SOUND_MODE
    )
    _attr_source_list = list(SOURCE_MAP.keys())
    _attr_sound_mode_list = list(SOUND_MODE_MAP.keys())

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry)

    @property
    def state(self) -> MediaPlayerState | None:
        data = self.coordinator.data
        if data is None:
            return None
        return MediaPlayerState.ON if data.get("power") else MediaPlayerState.OFF

    @property
    def source(self) -> str | None:
        return (self.coordinator.data or {}).get("source")

    @property
    def sound_mode(self) -> str | None:
        return (self.coordinator.data or {}).get("sound_mode")

    @property
    def volume_level(self) -> float | None:
        return (self.coordinator.data or {}).get("volume_level")

    @property
    def is_volume_muted(self) -> bool | None:
        return (self.coordinator.data or {}).get("muted")

    async def async_turn_on(self) -> None:
        await self.coordinator.async_send_command(CMD_POWER_ON)

    async def async_turn_off(self) -> None:
        await self.coordinator.async_send_command(CMD_POWER_OFF)

    async def async_set_volume_level(self, volume: float) -> None:
        """Set volume. HA 0.0-1.0 maps to AVX1 raw 0-800 (display 0.0-80.0)."""
        raw = max(0, min(800, int(round(volume * 800))))
        await self.coordinator.async_send_command(f"{CMD_VOLUME_SET}{raw:03d}")

    async def async_volume_up(self) -> None:
        await self.coordinator.async_send_command(CMD_VOLUME_UP)

    async def async_volume_down(self) -> None:
        await self.coordinator.async_send_command(CMD_VOLUME_DOWN)

    async def async_mute_volume(self, mute: bool) -> None:
        await self.coordinator.async_send_command(
            CMD_MUTE_ON if mute else CMD_MUTE_OFF
        )

    async def async_select_source(self, source: str) -> None:
        command = SOURCE_MAP.get(source)
        if command is None:
            raise ServiceValidationError(f"Unsupported source: {source}")
        await self.coordinator.async_send_command(command)

    async def async_select_sound_mode(self, sound_mode: str) -> None:
        command = SOUND_MODE_MAP.get(sound_mode)
        if command is None:
            raise ServiceValidationError(f"Unsupported sound mode: {sound_mode}")
        await self.coordinator.async_send_command(command)
