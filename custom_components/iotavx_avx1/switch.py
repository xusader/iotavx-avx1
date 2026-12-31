"""Switch platform for IOTAVX AVX1 – Mute toggle."""

from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CMD_MUTE_OFF, CMD_MUTE_ON
from .coordinator import IOTAVXAVX1Coordinator
from .entity import IOTAVXAVX1Entity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: IOTAVXAVX1Coordinator = entry.runtime_data.coordinator
    async_add_entities([IOTAVXAVX1MuteSwitch(coordinator, entry)])


class IOTAVXAVX1MuteSwitch(IOTAVXAVX1Entity, SwitchEntity):
    """Mute switch."""

    _attr_translation_key = "mute"
    _attr_icon = "mdi:volume-mute"

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "_mute")

    @property
    def is_on(self) -> bool:
        return bool((self.coordinator.data or {}).get("muted", False))

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_send_command(CMD_MUTE_ON)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_send_command(CMD_MUTE_OFF)
