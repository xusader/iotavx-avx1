"""Diagnostics support for IOTAVX AVX1."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    runtime_data = entry.runtime_data
    coordinator = runtime_data.coordinator
    protocol = runtime_data.protocol

    return {
        "config": {
            "serial_port": protocol.port,
        },
        "connection": {
            "connected": protocol.connected,
            "last_update_success": coordinator.last_update_success,
        },
        "device_status": coordinator.data or protocol.state.as_dict(),
        "recent_commands": protocol.command_log,
    }
