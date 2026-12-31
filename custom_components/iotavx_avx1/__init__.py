"""The IOTAVX AVX1 integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging

from serialx import SerialException

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryNotReady,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .const import (
    ATTR_CONFIG_ENTRY_ID,
    CMD_DIM,
    CONF_SCAN_INTERVAL,
    CONF_SERIAL_PORT,
    DOMAIN,
    MENU_COMMAND_DELAY_SECONDS,
    MENU_COMMAND_MAP,
    SCAN_INTERVAL_SECONDS,
)
from .coordinator import IOTAVXAVX1Coordinator
from .protocol import IOTAVXAVX1Protocol

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_CONNECT_ERRORS = (SerialException, OSError, TimeoutError, ValueError)


@dataclass
class IOTAVXAVX1RuntimeData:
    """Runtime data stored on the config entry."""

    protocol: IOTAVXAVX1Protocol
    coordinator: IOTAVXAVX1Coordinator


type IOTAVXAVX1ConfigEntry = ConfigEntry[IOTAVXAVX1RuntimeData]


def _async_get_coordinator(
    hass: HomeAssistant, call: ServiceCall
) -> IOTAVXAVX1Coordinator:
    """Resolve the coordinator for a service call."""
    entry_id = call.data.get(ATTR_CONFIG_ENTRY_ID)
    if entry_id:
        entry = hass.config_entries.async_get_entry(entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
        ):
            raise ServiceValidationError(
                f"IOTAVX AVX1 configuration entry {entry_id} is not loaded"
            )
        return entry.runtime_data.coordinator

    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        raise ServiceValidationError("No loaded IOTAVX AVX1 configuration entry")
    if len(entries) > 1:
        raise ServiceValidationError(
            "Multiple IOTAVX AVX1 entries configured; specify config_entry_id"
        )
    return entries[0].runtime_data.coordinator


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register integration services once."""
    service_schema = vol.Schema(
        {
            vol.Required("command"): cv.string,
            vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        }
    )
    dimmer_schema = vol.Schema(
        {
            vol.Required("level"): vol.All(vol.Coerce(int), vol.Range(min=0, max=10)),
            vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        }
    )
    navigate_schema = vol.Schema(
        {
            vol.Required("commands"): vol.All(cv.ensure_list, [cv.string]),
            vol.Optional(ATTR_CONFIG_ENTRY_ID): cv.string,
        }
    )

    async def handle_send_command(call: ServiceCall) -> None:
        coordinator = _async_get_coordinator(hass, call)
        await coordinator.async_send_command(call.data["command"])

    async def handle_set_dimmer(call: ServiceCall) -> None:
        coordinator = _async_get_coordinator(hass, call)
        level = int(call.data["level"])
        await coordinator.async_send_command(f"{CMD_DIM}{level:02d}")

    async def handle_navigate_menu(call: ServiceCall) -> None:
        coordinator = _async_get_coordinator(hass, call)
        commands: list[str] = []
        for item in call.data["commands"]:
            if item.startswith("@"):
                commands.append(item)
                continue
            command = MENU_COMMAND_MAP.get(item.lower())
            if command is None:
                raise ServiceValidationError(f"Unknown menu button: {item}")
            commands.append(command)

        for index, command in enumerate(commands):
            if index:
                await asyncio.sleep(MENU_COMMAND_DELAY_SECONDS)
            await coordinator.async_send_command(
                command, optimistic=False, schedule_refresh=False
            )
        if commands:
            coordinator.schedule_verify_refresh()

    if not hass.services.has_service(DOMAIN, "send_command"):
        hass.services.async_register(
            DOMAIN,
            "send_command",
            handle_send_command,
            schema=service_schema,
        )
    if not hass.services.has_service(DOMAIN, "set_dimmer"):
        hass.services.async_register(
            DOMAIN,
            "set_dimmer",
            handle_set_dimmer,
            schema=dimmer_schema,
        )
    if not hass.services.has_service(DOMAIN, "navigate_menu"):
        hass.services.async_register(
            DOMAIN,
            "navigate_menu",
            handle_navigate_menu,
            schema=navigate_schema,
        )

    return True


async def async_setup_entry(hass: HomeAssistant, entry: IOTAVXAVX1ConfigEntry) -> bool:
    """Set up IOTAVX AVX1 from a config entry."""
    port = entry.data[CONF_SERIAL_PORT]
    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, SCAN_INTERVAL_SECONDS)

    protocol = IOTAVXAVX1Protocol(port)
    try:
        await protocol.async_start()
    except _CONNECT_ERRORS as err:
        await protocol.async_stop()
        raise ConfigEntryNotReady(
            f"Could not connect to IOTAVX AVX1 on {port}: {err}"
        ) from err
    entry.async_on_unload(protocol.async_stop)

    coordinator = IOTAVXAVX1Coordinator(hass, entry, protocol, scan_interval)
    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await coordinator.async_shutdown()
        await protocol.async_stop()
        raise

    entry.runtime_data = IOTAVXAVX1RuntimeData(
        protocol=protocol,
        coordinator=coordinator,
    )

    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        await coordinator.async_shutdown()
        await protocol.async_stop()
        raise

    return True


async def async_unload_entry(hass: HomeAssistant, entry: IOTAVXAVX1ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        runtime_data = entry.runtime_data
        await runtime_data.coordinator.async_shutdown()
        await runtime_data.protocol.async_stop()
    return unload_ok
