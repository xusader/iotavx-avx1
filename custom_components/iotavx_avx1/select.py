"""Select platform for IOTAVX AVX1 – Input Source and Sound Mode."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import SOUND_MODE_MAP, SOURCE_MAP
from .coordinator import IOTAVXAVX1Coordinator
from .entity import IOTAVXAVX1Entity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IOTAVXAVX1Coordinator = entry.runtime_data.coordinator
    async_add_entities(
        [
            IOTAVXAVX1InputSelect(coordinator, entry),
            IOTAVXAVX1ModeSelect(coordinator, entry),
        ]
    )


class IOTAVXAVX1InputSelect(IOTAVXAVX1Entity, SelectEntity):
    """Input source selection."""

    _attr_translation_key = "input"
    _attr_icon = "mdi:video-input-hdmi"
    _attr_options = list(SOURCE_MAP.keys())

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "_input")

    @property
    def current_option(self) -> str | None:
        return (self.coordinator.data or {}).get("source")

    async def async_select_option(self, option: str) -> None:
        command = SOURCE_MAP.get(option)
        if command is None:
            raise ServiceValidationError(f"Unsupported source: {option}")
        await self.coordinator.async_send_command(command)


class IOTAVXAVX1ModeSelect(IOTAVXAVX1Entity, SelectEntity):
    """Sound mode selection."""

    _attr_translation_key = "sound_mode"
    _attr_icon = "mdi:surround-sound"
    _attr_options = list(SOUND_MODE_MAP.keys())

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "_mode")

    @property
    def current_option(self) -> str | None:
        return (self.coordinator.data or {}).get("sound_mode")

    async def async_select_option(self, option: str) -> None:
        command = SOUND_MODE_MAP.get(option)
        if command is None:
            raise ServiceValidationError(f"Unsupported sound mode: {option}")
        await self.coordinator.async_send_command(command)
