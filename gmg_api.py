"""GMG (Green Mountain Grills) UDP API client.

Pure Python async client for communicating with GMG grills over UDP.
No Home Assistant dependencies — uses only standard library and integration constants.
"""

from __future__ import annotations

import asyncio
import logging
import socket
from dataclasses import dataclass
from enum import IntEnum

from .const import (
    BYTE_FIRE_STATE,
    BYTE_FIRE_STATE_PERCENT,
    BYTE_GRILL_MODE,
    BYTE_GRILL_SET_TEMP_HIGH,
    BYTE_GRILL_SET_TEMP_LOW,
    BYTE_GRILL_STATE,
    BYTE_GRILL_TEMP_HIGH,
    BYTE_GRILL_TEMP_LOW,
    BYTE_GRILL_TYPE,
    BYTE_PROBE1_SET_TEMP_HIGH,
    BYTE_PROBE1_SET_TEMP_LOW,
    BYTE_PROBE1_TEMP_HIGH,
    BYTE_PROBE1_TEMP_LOW,
    BYTE_PROBE2_SET_TEMP_HIGH,
    BYTE_PROBE2_SET_TEMP_LOW,
    BYTE_PROBE2_TEMP_HIGH,
    BYTE_PROBE2_TEMP_LOW,
    BYTE_PROFILE_END,
    BYTE_WARN_CODE,
    CMD_GET_FIRMWARE,
    CMD_GET_GRILL_ID,
    CMD_GET_STATUS,
    CMD_POWER_OFF,
    CMD_POWER_ON,
    CMD_POWER_ON_COLD_SMOKE,
    CMD_SET_GRILL_TEMP,
    CMD_SET_PROBE_TEMP,
    DEFAULT_PORT,
    DEFAULT_RETRIES,
    DEFAULT_RETRY_DELAY,
    DEFAULT_TIMEOUT,
    MAX_GRILL_TEMP_F,
    MAX_PROBE_TEMP_F,
    MIN_GRILL_TEMP_F,
    MIN_PROBE_TEMP_F,
    PROBE_DISCONNECTED_TEMP_F,
    RESPONSE_OK,
    RESPONSE_PREFIX,
    FireState,
    GrillState,
    WarnCode,
)

_LOGGER = logging.getLogger(__name__)


class GMGError(Exception):
    """Base exception for GMG API errors."""


class GMGConnectionError(GMGError):
    """Connection/communication error with the grill."""


class GMGCommandError(GMGError):
    """Grill rejected or failed to execute a command."""


@dataclass
class GrillStatus:
    """Parsed grill status from UDP response."""

    # Temperatures (Fahrenheit, protocol native)
    grill_temp: int
    probe1_temp: int | None  # None if probe disconnected
    probe2_temp: int | None  # None if probe disconnected or not supported
    grill_set_temp: int
    probe1_set_temp: int
    probe2_set_temp: int

    # State enums
    grill_state: GrillState
    fire_state: FireState
    warn_code: WarnCode

    # Additional data
    fire_state_percent: int
    grill_mode: int
    grill_type: int
    profile_end: int

    # Derived flags
    low_pellet_alarm: bool
    probe1_connected: bool
    probe2_connected: bool

    @property
    def is_on(self) -> bool:
        """Return True if grill is on (heating or fan mode)."""
        return self.grill_state in (GrillState.ON, GrillState.FAN, GrillState.REMAIN)


class GMGClient:
    """Async UDP client for Green Mountain Grills."""

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        timeout: float = DEFAULT_TIMEOUT,
        retries: int = DEFAULT_RETRIES,
        retry_delay: float = DEFAULT_RETRY_DELAY,
    ) -> None:
        """Initialize the GMG client."""
        self._host = host
        self._port = port
        self._timeout = timeout
        self._retries = retries
        self._retry_delay = retry_delay

    @property
    def host(self) -> str:
        """Return the grill host address."""
        return self._host

    @property
    def port(self) -> int:
        """Return the grill UDP port."""
        return self._port

    def _send_udp_blocking(self, command: str) -> bytes:
        """Send a UDP command and receive response (blocking).

        This runs in an executor thread to avoid blocking the event loop.
        """
        data = command.encode("ascii")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(self._timeout)
        try:
            sock.sendto(data, (self._host, self._port))
            response, _ = sock.recvfrom(1024)
            return response
        finally:
            sock.close()

    async def _send_command(self, command: str) -> bytes:
        """Send a UDP command with retry logic.

        Returns the raw response bytes.
        Raises GMGConnectionError after all retries exhausted.
        """
        loop = asyncio.get_running_loop()
        last_error: Exception | None = None

        for attempt in range(1, self._retries + 1):
            try:
                response = await loop.run_in_executor(
                    None, self._send_udp_blocking, command
                )
                return response
            except (TimeoutError, OSError) as err:
                last_error = err
                _LOGGER.debug(
                    "GMG command '%s' attempt %d/%d failed: %s",
                    command,
                    attempt,
                    self._retries,
                    err,
                )
                if attempt < self._retries:
                    await asyncio.sleep(self._retry_delay)

        raise GMGConnectionError(
            f"Failed to communicate with grill at {self._host}:{self._port} "
            f"after {self._retries} attempts: {last_error}"
        )

    async def _send_command_expect_ok(self, command: str) -> None:
        """Send a command and validate OK response."""
        response = await self._send_command(command)
        response_str = response.decode("ascii", errors="ignore").strip()
        if RESPONSE_OK not in response_str:
            raise GMGCommandError(
                f"Grill did not acknowledge command '{command}': got '{response_str}'"
            )

    @staticmethod
    def _parse_temp(data: bytes, low_byte: int, high_byte: int) -> int:
        """Parse a 2-byte little-endian temperature value."""
        if len(data) <= high_byte:
            return 0
        return data[low_byte] + data[high_byte] * 256

    @staticmethod
    def _parse_probe_temp(raw_temp: int) -> int | None:
        """Parse probe temperature, returning None if disconnected."""
        if raw_temp >= PROBE_DISCONNECTED_TEMP_F:
            return None
        return raw_temp

    @staticmethod
    def _safe_enum(enum_class: type[IntEnum], value: int, default: IntEnum) -> IntEnum:
        """Safely convert int to enum, returning default if invalid."""
        try:
            return enum_class(value)
        except ValueError:
            _LOGGER.warning(
                "Unknown %s value: %d, using default %s",
                enum_class.__name__,
                value,
                default,
            )
            return default

    def _parse_status(self, data: bytes) -> GrillStatus:
        """Parse binary status response into GrillStatus dataclass."""
        if len(data) < 36:
            # Short responses are typically truncated UDP packets — treat as
            # a connection issue so the retry logic can handle it
            raise GMGConnectionError(
                f"Status response too short: {len(data)} bytes (expected >= 36)"
            )

        # Verify prefix
        if data[0:2] != RESPONSE_PREFIX:
            raise GMGConnectionError(
                f"Invalid status response prefix: {data[0:2]!r} (expected {RESPONSE_PREFIX!r})"
            )

        # Parse temperatures
        grill_temp = self._parse_temp(data, BYTE_GRILL_TEMP_LOW, BYTE_GRILL_TEMP_HIGH)
        raw_probe1 = self._parse_temp(
            data, BYTE_PROBE1_TEMP_LOW, BYTE_PROBE1_TEMP_HIGH
        )
        raw_probe2 = self._parse_temp(
            data, BYTE_PROBE2_TEMP_LOW, BYTE_PROBE2_TEMP_HIGH
        )
        grill_set_temp = self._parse_temp(
            data, BYTE_GRILL_SET_TEMP_LOW, BYTE_GRILL_SET_TEMP_HIGH
        )
        probe1_set_temp = self._parse_temp(
            data, BYTE_PROBE1_SET_TEMP_LOW, BYTE_PROBE1_SET_TEMP_HIGH
        )
        probe2_set_temp = self._parse_temp(
            data, BYTE_PROBE2_SET_TEMP_LOW, BYTE_PROBE2_SET_TEMP_HIGH
        )

        # Parse state enums
        grill_state = self._safe_enum(
            GrillState, data[BYTE_GRILL_STATE], GrillState.OFF
        )
        fire_state = self._safe_enum(
            FireState, data[BYTE_FIRE_STATE], FireState.DEFAULT
        )
        warn_code = self._safe_enum(WarnCode, data[BYTE_WARN_CODE], WarnCode.NONE)

        # Additional data
        fire_state_percent = data[BYTE_FIRE_STATE_PERCENT]
        grill_mode = data[BYTE_GRILL_MODE]
        grill_type = data[BYTE_GRILL_TYPE]
        profile_end = data[BYTE_PROFILE_END]

        # Derived flags
        probe1_connected = raw_probe1 < PROBE_DISCONNECTED_TEMP_F
        probe2_connected = raw_probe2 < PROBE_DISCONNECTED_TEMP_F
        low_pellet_alarm = warn_code == WarnCode.LOW_PELLET

        return GrillStatus(
            grill_temp=grill_temp,
            probe1_temp=self._parse_probe_temp(raw_probe1),
            probe2_temp=self._parse_probe_temp(raw_probe2),
            grill_set_temp=grill_set_temp,
            probe1_set_temp=probe1_set_temp,
            probe2_set_temp=probe2_set_temp,
            grill_state=grill_state,
            fire_state=fire_state,
            warn_code=warn_code,
            fire_state_percent=fire_state_percent,
            grill_mode=grill_mode,
            grill_type=grill_type,
            profile_end=profile_end,
            low_pellet_alarm=low_pellet_alarm,
            probe1_connected=probe1_connected,
            probe2_connected=probe2_connected,
        )

    async def async_get_status(self) -> GrillStatus:
        """Get current grill status."""
        response = await self._send_command(CMD_GET_STATUS)
        return self._parse_status(response)

    async def async_set_grill_temperature(self, temp_f: int) -> None:
        """Set grill target temperature (Fahrenheit)."""
        if not (MIN_GRILL_TEMP_F <= temp_f <= MAX_GRILL_TEMP_F):
            raise GMGCommandError(
                f"Grill temperature {temp_f}°F out of range "
                f"({MIN_GRILL_TEMP_F}-{MAX_GRILL_TEMP_F}°F)"
            )
        cmd = CMD_SET_GRILL_TEMP.format(temp_f)
        await self._send_command_expect_ok(cmd)
        _LOGGER.debug("Set grill temperature to %d°F", temp_f)

    async def async_set_probe_temperature(self, temp_f: int) -> None:
        """Set probe 1 target/alert temperature (Fahrenheit)."""
        if not (MIN_PROBE_TEMP_F <= temp_f <= MAX_PROBE_TEMP_F):
            raise GMGCommandError(
                f"Probe temperature {temp_f}°F out of range "
                f"({MIN_PROBE_TEMP_F}-{MAX_PROBE_TEMP_F}°F)"
            )
        cmd = CMD_SET_PROBE_TEMP.format(temp_f)
        await self._send_command_expect_ok(cmd)
        _LOGGER.debug("Set probe target temperature to %d°F", temp_f)

    async def async_power_on(self) -> None:
        """Power on the grill."""
        await self._send_command_expect_ok(CMD_POWER_ON)
        _LOGGER.info("Grill powered on")

    async def async_power_off(self) -> None:
        """Power off the grill."""
        await self._send_command_expect_ok(CMD_POWER_OFF)
        _LOGGER.info("Grill powered off")

    async def async_power_on_cold_smoke(self) -> None:
        """Power on the grill in cold smoke (fan only) mode."""
        await self._send_command_expect_ok(CMD_POWER_ON_COLD_SMOKE)
        _LOGGER.info("Grill powered on in cold smoke mode")

    async def async_get_grill_id(self) -> str:
        """Get the grill serial number / ID."""
        response = await self._send_command(CMD_GET_GRILL_ID)
        grill_id = response.decode("ascii", errors="ignore").strip()
        _LOGGER.debug("Grill ID: %s", grill_id)
        return grill_id

    async def async_get_firmware(self) -> str:
        """Get the grill firmware version."""
        response = await self._send_command(CMD_GET_FIRMWARE)
        firmware = response.decode("ascii", errors="ignore").strip()
        _LOGGER.debug("Grill firmware: %s", firmware)
        return firmware

    async def async_test_connection(self) -> str:
        """Test connection to the grill by requesting its ID.

        Returns the grill ID string on success.
        Raises GMGConnectionError on failure.
        """
        return await self.async_get_grill_id()