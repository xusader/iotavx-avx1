"""Config flow for IOTAVX AVX1 integration."""

from __future__ import annotations

import glob
import logging
import os
from typing import Any

import serialx

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import SerialPortSelector
import voluptuous as vol

from .const import (
    CONF_NAME,
    CONF_SCAN_INTERVAL,
    CONF_SERIAL_PORT,
    DEFAULT_NAME,
    DOMAIN,
    SCAN_INTERVAL_SECONDS,
)
from .protocol import IOTAVXAVX1Protocol

_LOGGER = logging.getLogger(__name__)


def _get_serial_ports() -> list[str]:
    """List available serial ports including /dev/serial/by-id/ symlinks."""
    ports: list[str] = []

    try:
        for port in serialx.list_serial_ports():
            if port.device:
                ports.append(port.device)
    except Exception:  # noqa: BLE001
        _LOGGER.debug("Could not enumerate serial ports with serialx", exc_info=True)

    by_id_dir = "/dev/serial/by-id"
    if os.path.isdir(by_id_dir):
        for link in sorted(glob.glob(f"{by_id_dir}/*")):
            if os.path.exists(link):
                ports.append(link)

    return sorted(set(ports))


async def _validate_connection(hass: HomeAssistant, port: str) -> bool:
    """Validate that the serial port can be opened."""
    protocol = IOTAVXAVX1Protocol(port)
    return await protocol.test_connection()


class IOTAVXAVX1ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for IOTAVX AVX1."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> IOTAVXAVX1OptionsFlow:
        """Return the options flow handler."""
        return IOTAVXAVX1OptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            port = user_input[CONF_SERIAL_PORT].strip()
            name = user_input.get(CONF_NAME, DEFAULT_NAME).strip() or DEFAULT_NAME

            # Check uniqueness
            await self.async_set_unique_id(port)
            self._abort_if_unique_id_configured()

            # Validate connection
            if await _validate_connection(self.hass, port):
                return self.async_create_entry(
                    title=name,
                    data={
                        CONF_SERIAL_PORT: port,
                        CONF_NAME: name,
                    },
                )
            errors["base"] = "cannot_connect"

        available_ports = await self.hass.async_add_executor_job(_get_serial_ports)
        default_port = next(
            (p for p in available_ports if "/dev/serial/by-id/" in p),
            available_ports[0] if available_ports else "/dev/ttyUSB0",
        )

        schema = vol.Schema(
            {
                vol.Required(CONF_SERIAL_PORT): SerialPortSelector(),
                vol.Optional(CONF_NAME, default=DEFAULT_NAME): str,
            }
        )
        suggested_values = (
            dict(user_input)
            if user_input is not None
            else {CONF_SERIAL_PORT: default_port, CONF_NAME: DEFAULT_NAME}
        )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, suggested_values),
            errors=errors,
            description_placeholders={
                "ports": ", ".join(available_ports) if available_ports else "keine erkannt",
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Allow changing the serial port of an existing entry."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            port = user_input[CONF_SERIAL_PORT].strip()
            existing = self.hass.config_entries.async_entry_for_domain_unique_id(
                DOMAIN, port
            )
            if existing is not None and existing.entry_id != entry.entry_id:
                return self.async_abort(reason="already_configured")

            if port == entry.data[CONF_SERIAL_PORT] or await _validate_connection(
                self.hass, port
            ):
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=port,
                    data_updates={CONF_SERIAL_PORT: port},
                )
            errors["base"] = "cannot_connect"

        schema = vol.Schema({vol.Required(CONF_SERIAL_PORT): SerialPortSelector()})
        suggested_values = (
            dict(user_input)
            if user_input is not None
            else {CONF_SERIAL_PORT: entry.data[CONF_SERIAL_PORT]}
        )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(schema, suggested_values),
            errors=errors,
        )


class IOTAVXAVX1OptionsFlow(OptionsFlowWithReload):
    """Handle options for IOTAVX AVX1."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, SCAN_INTERVAL_SECONDS
        )

        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_SCAN_INTERVAL,
                    default=current_interval,
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=120)),
            }
        )

        return self.async_show_form(step_id="init", data_schema=schema)
