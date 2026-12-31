"""Async serial communication for the IOTAVX AVX1.

Uses the same async serial stack as the built-in Home Assistant serial
integration (`serialx`): a persistent reader task handles unsolicited DIM
heartbeats and command responses, while commands are serialized through a
lock. The connection is re-established automatically with exponential backoff.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
import logging
import re
import time
from typing import Any

import serialx
from serialx import Parity, SerialException, StopBits

from .const import (
    CMD_DIM,
    CMD_MUTE_OFF,
    CMD_MUTE_ON,
    CMD_STATUS,
    CMD_VOLUME_SET,
    POWER_STALE_AFTER_SECONDS,
    RECONNECT_INITIAL_DELAY_SECONDS,
    RECONNECT_MAX_DELAY_SECONDS,
    SERIAL_BAUDRATE,
    SERIAL_BYTESIZE,
    SERIAL_PARITY,
    SERIAL_READ_IDLE_SECONDS,
    SERIAL_STOPBITS,
    SERIAL_TIMEOUT,
    SOURCE_MAP,
    SOUND_MODE_MAP,
)

_LOGGER = logging.getLogger(__name__)

_COMMAND_TO_SOURCE: dict[str, str] = {v: k for k, v in SOURCE_MAP.items()}
_COMMAND_TO_MODE: dict[str, str] = {v: k for k, v in SOUND_MODE_MAP.items()}


class AVX1State:
    """Current known state of the AVX1."""

    def __init__(self) -> None:
        self.power: bool = False
        self.volume_raw: int = 0
        self.muted: bool = False
        self.source: str | None = None
        self.sound_mode: str | None = None
        self.dimmer: int = 0
        self.last_update: float = 0.0

    @property
    def volume_level(self) -> float:
        """Convert raw volume to HA level (0.0-1.0).

        AVX1 volume: 0.0-80.0 on display, raw @14K values 0-800.
        HA slider 0.0-1.0 maps to raw 0-800.
        """
        return max(0.0, min(1.0, self.volume_raw / 800.0))

    def as_dict(self) -> dict[str, Any]:
        return {
            "power": self.power,
            "volume_raw": self.volume_raw,
            "volume_level": self.volume_level,
            "muted": self.muted,
            "source": self.source,
            "sound_mode": self.sound_mode,
            "dimmer": self.dimmer,
            "last_update": self.last_update,
        }


class IOTAVXAVX1Protocol:
    """Async serial protocol handler for the IOTAVX AVX1."""

    def __init__(self, port: str) -> None:
        self._port = port
        self._serial: serialx.AsyncSerial | None = None
        self._connected = False
        self._closing = False
        self._supervisor_task: asyncio.Task[None] | None = None
        self._command_lock = asyncio.Lock()
        self._rx_event = asyncio.Event()
        self._command_log: list[dict[str, Any]] = []
        self.state = AVX1State()
        self._last_dim: float = 0.0

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def port(self) -> str:
        return self._port

    @property
    def command_log(self) -> list[dict[str, Any]]:
        return self._command_log[-50:]

    async def _async_connect(self) -> None:
        """Open the serial port once. Raises on failure."""
        serial = serialx.async_serial_for_url(
            self._port,
            baudrate=SERIAL_BAUDRATE,
            byte_size=SERIAL_BYTESIZE,
            parity=Parity(SERIAL_PARITY),
            stopbits=StopBits(SERIAL_STOPBITS),
            write_timeout=SERIAL_TIMEOUT,
        )
        await serial.open()
        self._serial = serial
        self._connected = True
        _LOGGER.info("Connected to IOTAVX AVX1 on %s", self._port)

    async def _async_close_serial(self) -> None:
        """Close the current serial connection if any."""
        serial = self._serial
        self._serial = None
        self._connected = False
        if serial is not None:
            with suppress(Exception):
                await serial.close()

    async def async_start(self) -> None:
        """Open the port and start the background reader/reconnect task."""
        if self._supervisor_task is not None:
            return
        self._closing = False
        await self._async_connect()
        self._supervisor_task = asyncio.create_task(
            self._supervisor(), name=f"iotavx_avx1_{self._port}"
        )

    async def async_stop(self) -> None:
        """Stop the reader/reconnect task and close the port."""
        self._closing = True
        task = self._supervisor_task
        self._supervisor_task = None
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        await self._async_close_serial()

    async def _supervisor(self) -> None:
        """Read lines and reconnect with exponential backoff on errors."""
        delay = RECONNECT_INITIAL_DELAY_SECONDS
        while not self._closing:
            try:
                if self._serial is None:
                    await self._async_connect()
                    delay = RECONNECT_INITIAL_DELAY_SECONDS
                serial = self._serial
                if serial is None:
                    continue
                await self._read_loop(serial)
            except asyncio.CancelledError:
                raise
            except (
                SerialException,
                OSError,
                TimeoutError,
                ValueError,
                asyncio.IncompleteReadError,
            ) as err:
                if not self._closing:
                    _LOGGER.warning(
                        "Serial connection to IOTAVX AVX1 on %s failed: %s",
                        self._port,
                        err,
                    )
            finally:
                if not self._closing:
                    await self._async_close_serial()

            if self._closing:
                break

            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                raise
            delay = min(delay * 2, RECONNECT_MAX_DELAY_SECONDS)

    async def _read_loop(self, serial: serialx.AsyncSerial) -> None:
        """Continuously read and parse chunks from the device.

        The AVX1 may send DIM heartbeats without a newline, so messages are
        split on CR/LF and an idle timeout flushes unterminated messages.
        """
        buffer = ""
        while not self._closing:
            try:
                async with asyncio.timeout(SERIAL_READ_IDLE_SECONDS):
                    chunk = await serial.read(256)
            except TimeoutError:
                if buffer:
                    message = buffer.strip()
                    buffer = ""
                    if message:
                        _LOGGER.debug("RX ← %s", message)
                        self._parse_response(message)
                continue
            except asyncio.CancelledError:
                raise
            except (SerialException, OSError):
                raise

            if not chunk:
                if not self._closing:
                    _LOGGER.warning(
                        "Serial connection to IOTAVX AVX1 on %s was closed",
                        self._port,
                    )
                return

            buffer += chunk.decode("utf-8", errors="replace")
            parts = re.split(r"[\r\n]+", buffer)
            buffer = parts.pop()
            for part in parts:
                message = part.strip()
                if not message:
                    continue
                _LOGGER.debug("RX ← %s", message)
                self._parse_response(message)

    async def async_send_command(
        self, command: str, *, wait_for_response: bool = False
    ) -> None:
        """Send a command wrapped in single quotes.

        The AVX1 expects commands like: '@112' (with quotes).
        Raises ConnectionError / SerialException on failure.
        """
        async with self._command_lock:
            serial = self._serial
            if not self._connected or serial is None or not serial.is_open:
                self._log_cmd(command, False, "not connected")
                raise ConnectionError("Not connected to IOTAVX AVX1")

            if wait_for_response:
                self._rx_event.clear()

            payload = f"'{command}'"
            try:
                async with asyncio.timeout(SERIAL_TIMEOUT):
                    await serial.write(payload.encode())
            except (SerialException, OSError, TimeoutError) as err:
                _LOGGER.error("Failed to send command %s: %s", command, err)
                self._log_cmd(command, False, str(err))
                await self._async_close_serial()
                raise ConnectionError(f"Serial write failed: {err}") from err

            _LOGGER.debug("TX → %s", payload)
            self._log_cmd(command, True)

        if wait_for_response:
            with suppress(TimeoutError):
                async with asyncio.timeout(SERIAL_TIMEOUT):
                    await self._rx_event.wait()

    def _parse_response(self, response: str) -> None:
        """Parse any response from the AVX1 and update state."""
        changed = False

        # DIM heartbeat: DIM3*
        dim_match = re.search(r"DIM(\d+)\*", response)
        if dim_match:
            self.state.dimmer = min(10, int(dim_match.group(1)))
            self.state.power = True
            self._last_dim = time.time()
            changed = True
            _LOGGER.debug("Parsed DIM=%d", self.state.dimmer)

        # Volume: '@14K380'
        vol_match = re.search(r"@14K(\d+)", response)
        if vol_match:
            self.state.volume_raw = min(800, int(vol_match.group(1)))
            changed = True
            _LOGGER.debug("Parsed VOL=%d", self.state.volume_raw)

        # Command echoes: '@11B', '@11Q', etc.
        for cmd_match in re.finditer(r"'(@[^']+)'", response):
            cmd = cmd_match.group(1)
            if cmd.startswith("@14K"):
                continue

            src = _COMMAND_TO_SOURCE.get(cmd)
            if src:
                self.state.source = src
                changed = True
                continue

            mode = _COMMAND_TO_MODE.get(cmd)
            if mode:
                self.state.sound_mode = mode
                changed = True
                continue

            if cmd == CMD_MUTE_ON:
                self.state.muted = True
                changed = True
            elif cmd == CMD_MUTE_OFF:
                self.state.muted = False
                changed = True
            elif cmd.startswith(CMD_VOLUME_SET):
                raw = cmd[len(CMD_VOLUME_SET) :]
                if raw.isdigit():
                    self.state.volume_raw = min(800, int(raw))
                    changed = True
            elif cmd.startswith(CMD_DIM):
                level = cmd[len(CMD_DIM) :]
                if level.isdigit():
                    self.state.dimmer = min(10, int(level))
                    changed = True

        if changed:
            self.state.last_update = time.time()
        self._rx_event.set()

    def apply_optimistic(self, command: str) -> None:
        """Apply state changes that can be derived directly from a command.

        Power is intentionally not changed here: the integration reports
        "on" only after a real DIM heartbeat from the device.
        """
        if command == CMD_MUTE_ON:
            self.state.muted = True
        elif command == CMD_MUTE_OFF:
            self.state.muted = False

        src = _COMMAND_TO_SOURCE.get(command)
        if src:
            self.state.source = src

        mode = _COMMAND_TO_MODE.get(command)
        if mode:
            self.state.sound_mode = mode

        if command.startswith(CMD_VOLUME_SET):
            raw = command[len(CMD_VOLUME_SET) :]
            if raw.isdigit():
                self.state.volume_raw = min(800, int(raw))

        if command.startswith(CMD_DIM):
            level = command[len(CMD_DIM) :]
            if level.isdigit():
                self.state.dimmer = min(10, int(level))

        self.state.last_update = time.time()

    async def async_query_status(self) -> dict[str, Any]:
        """Query status and return state dict.

        If no DIM heartbeat was seen recently, the device is off or in standby.
        """
        await self.async_send_command(CMD_STATUS, wait_for_response=True)
        if time.time() - self._last_dim > POWER_STALE_AFTER_SECONDS:
            self.state.power = False
        return self.state.as_dict()

    def _log_cmd(self, cmd: str, ok: bool, err: str | None = None) -> None:
        entry: dict[str, Any] = {"time": time.time(), "command": cmd, "success": ok}
        if err:
            entry["error"] = err
        self._command_log.append(entry)
        if len(self._command_log) > 50:
            self._command_log = self._command_log[-50:]

    # For config flow compatibility
    async def test_connection(self) -> bool:
        try:
            await self.async_start()
        except (SerialException, OSError, TimeoutError, ValueError):
            return False
        finally:
            await self.async_stop()
        return True
