"""Sensor platform for the IOTAVX AVX1."""

from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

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
            IOTAVXAVX1StatusSensor(coordinator, entry),
            IOTAVXAVX1SourceSensor(coordinator, entry),
        ]
    )


class IOTAVXAVX1StatusSensor(IOTAVXAVX1Entity, SensorEntity):
    """Connection status diagnostic sensor."""

    _attr_translation_key = "connection_status"
    _attr_icon = "mdi:lan-connect"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "_status")

    @property
    def available(self) -> bool:
        return True

    @property
    def native_value(self) -> str:
        return "Verbunden" if self._protocol.connected else "Getrennt"

    @property
    def extra_state_attributes(self) -> dict[str, object]:
        state = self._protocol.state
        return {
            "connected": self._protocol.connected,
            "port": self._protocol.port,
            "volume_raw": state.volume_raw,
            "dimmer": state.dimmer,
        }


class IOTAVXAVX1SourceSensor(IOTAVXAVX1Entity, SensorEntity):
    """Current source sensor."""

    _attr_translation_key = "source"
    _attr_icon = "mdi:video-input-hdmi"

    def __init__(
        self, coordinator: IOTAVXAVX1Coordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry, "_source_sensor")

    @property
    def native_value(self) -> str | None:
        return (self.coordinator.data or {}).get("source")
