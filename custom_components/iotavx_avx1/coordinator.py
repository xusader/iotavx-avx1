"""DataUpdateCoordinator for the IOTAVX AVX1."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from serialx import SerialException

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, SCAN_INTERVAL_SECONDS, VERIFY_REFRESH_DELAY_SECONDS
from .protocol import IOTAVXAVX1Protocol

_LOGGER = logging.getLogger(__name__)

_COMMAND_ERRORS = (ConnectionError, SerialException, OSError, TimeoutError)


class IOTAVXAVX1Coordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator that polls the device via the async serial protocol."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        protocol: IOTAVXAVX1Protocol,
        scan_interval: int = SCAN_INTERVAL_SECONDS,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.protocol = protocol
        self._verify_unsub: CALLBACK_TYPE | None = None
        self._shutdown_complete = False

    async def _async_update_data(self) -> dict[str, Any]:
        """Poll the device via the async serial protocol."""
        try:
            return await self.protocol.async_query_status()
        except _COMMAND_ERRORS as err:
            raise UpdateFailed(
                f"IOTAVX AVX1 on {self.protocol.port} is unavailable: {err}"
            ) from err

    async def async_send_command(
        self,
        command: str,
        *,
        optimistic: bool = True,
        schedule_refresh: bool = True,
    ) -> None:
        """Send a command through the serialized protocol connection."""
        try:
            await self.protocol.async_send_command(command)
        except _COMMAND_ERRORS as err:
            raise HomeAssistantError(
                f"Failed to send command {command!r} to IOTAVX AVX1: {err}"
            ) from err

        if optimistic:
            self.protocol.apply_optimistic(command)
        self.async_set_updated_data(self.protocol.state.as_dict())
        if schedule_refresh:
            self.schedule_verify_refresh()

    @callback
    def schedule_verify_refresh(
        self, delay: float = VERIFY_REFRESH_DELAY_SECONDS
    ) -> None:
        """Schedule a real device poll shortly after a user command."""
        if self._verify_unsub is not None:
            self._verify_unsub()

        async def _refresh(_now: datetime) -> None:
            self._verify_unsub = None
            await self.async_request_refresh()

        self._verify_unsub = async_call_later(self.hass, delay, _refresh)

    async def async_shutdown(self) -> None:
        """Cancel pending verification refresh and shut down the coordinator."""
        if self._shutdown_complete:
            return
        self._shutdown_complete = True
        if self._verify_unsub is not None:
            self._verify_unsub()
            self._verify_unsub = None
        await super().async_shutdown()
