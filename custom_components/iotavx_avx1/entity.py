"""Shared entity base for the IOTAVX AVX1 integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_NAME, DEFAULT_NAME, DOMAIN
from .coordinator import IOTAVXAVX1Coordinator
from .protocol import IOTAVXAVX1Protocol


class IOTAVXAVX1Entity(CoordinatorEntity[IOTAVXAVX1Coordinator]):
    """Base entity with shared device info and coordinator access."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: IOTAVXAVX1Coordinator,
        entry: ConfigEntry,
        unique_id_suffix: str = "",
    ) -> None:
        super().__init__(coordinator)
        self._protocol: IOTAVXAVX1Protocol = coordinator.protocol
        self._attr_unique_id = f"iotavx_avx1_{entry.entry_id}{unique_id_suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
            manufacturer="IOTAVX",
            model="AVX1",
        )
