"""Number platform for IOTAVX AVX1 – Volume and Dimmer."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CMD_DIM, CMD_VOLUME_SET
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
            IOTAVXAVX1VolumeSlider(coordinator, entry),
            IOTAVXAVX1Dimmer(coordinator, entry),
        ]
    )


class IOTAVXAVX1VolumeSlider(IOTAVXAVX1Entity, NumberEntity):
    """Volume slider showing 0.0–80.0, matching the AVX1 display."""

    _attr_translation_key = "volume"
    _attr_native_min_value = 0.0
    _attr_native_max_value = 80.0
    _attr_native_step = 0.5
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:volume-high"
    _attr_native_unit_of_measurement = "dB"

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "_volume")

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data
        if data is None or "volume_raw" not in data:
            return None
        return data["volume_raw"] / 10.0

    async def async_set_native_value(self, value: float) -> None:
        """Set volume. Display value 40.0 -> raw 400 -> '@11P400'."""
        raw = max(0, min(800, int(round(value * 10))))
        await self.coordinator.async_send_command(f"{CMD_VOLUME_SET}{raw:03d}")


class IOTAVXAVX1Dimmer(IOTAVXAVX1Entity, NumberEntity):
    """Display dimmer control (0–10)."""

    _attr_translation_key = "dimmer"
    _attr_native_min_value = 0
    _attr_native_max_value = 10
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:brightness-6"

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "_dimmer")

    @property
    def native_value(self) -> int | None:
        data = self.coordinator.data
        if data is None:
            return None
        return data.get("dimmer")

    async def async_set_native_value(self, value: float) -> None:
        level = max(0, min(10, int(round(value))))
        await self.coordinator.async_send_command(f"{CMD_DIM}{level:02d}")
