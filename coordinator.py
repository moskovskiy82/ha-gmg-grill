"""DataUpdateCoordinator for GMG Grill integration."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    GRILL_WARMUP_TEMP_F,
    MAX_CONSECUTIVE_ERRORS,
    OFFLINE_SCAN_INTERVAL,
    GrillState,
)
from .gmg_api import GMGClient, GMGConnectionError, GMGError, GrillStatus

_LOGGER = logging.getLogger(__name__)


class GMGCoordinator(DataUpdateCoordinator[GrillStatus]):
    """Coordinator for polling GMG grill status."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: GMGClient,
        serial_number: str,
        config_entry: ConfigEntry,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=f"GMG {serial_number}",
            config_entry=config_entry,
            update_interval=timedelta(seconds=DEFAULT_SCAN_INTERVAL),
        )
        self.client = client
        self.serial_number = serial_number
        self._consecutive_errors: int = 0
        self._was_unavailable: bool = False
        self._pending_target_temp: int | None = None

    def set_pending_target_temp(self, temp_f: int) -> None:
        """Queue a target temperature to be sent when grill is ready.

        Used when user sets temperature while grill is still warming up.
        The temperature will be sent automatically once grill reaches
        the warmup threshold.
        """
        self._pending_target_temp = temp_f
        _LOGGER.info(
            "Queued target temperature %d°F — will be sent when grill warms up",
            temp_f,
        )

    def clear_pending_target_temp(self) -> None:
        """Clear any pending target temperature."""
        self._pending_target_temp = None

    @property
    def pending_target_temp(self) -> int | None:
        """Return the pending target temperature, if any."""
        return self._pending_target_temp

    async def _async_update_data(self) -> GrillStatus:
        """Fetch grill status from the API."""
        try:
            status = await self.client.async_get_status()
        except GMGConnectionError as err:
            self._consecutive_errors += 1

            if self._consecutive_errors == 1:
                _LOGGER.warning(
                    "Grill %s is not responding: %s",
                    self.serial_number,
                    err,
                )
                self._was_unavailable = True
            elif self._consecutive_errors >= MAX_CONSECUTIVE_ERRORS:
                # Slow down polling when grill is offline
                self.update_interval = timedelta(seconds=OFFLINE_SCAN_INTERVAL)
                _LOGGER.debug(
                    "Grill %s offline, slowing poll interval to %ds",
                    self.serial_number,
                    OFFLINE_SCAN_INTERVAL,
                )

            raise UpdateFailed(
                f"Unable to communicate with grill: {err}"
            ) from err
        except GMGError as err:
            raise UpdateFailed(f"Error getting grill status: {err}") from err

        # Connection restored
        if self._was_unavailable:
            _LOGGER.info(
                "Grill %s is back online",
                self.serial_number,
            )
            self._was_unavailable = False

        self._consecutive_errors = 0
        self.update_interval = timedelta(seconds=DEFAULT_SCAN_INTERVAL)

        # Handle pending target temperature
        await self._apply_pending_target_temp(status)

        return status

    async def _apply_pending_target_temp(self, status: GrillStatus) -> None:
        """Send pending target temperature if grill is ready."""
        if self._pending_target_temp is None:
            return

        if status.grill_state != GrillState.ON:
            # Grill turned off — clear pending temp
            if status.grill_state == GrillState.OFF:
                _LOGGER.info(
                    "Grill turned off, clearing pending target temperature %d°F",
                    self._pending_target_temp,
                )
                self._pending_target_temp = None
            return

        if status.grill_temp < GRILL_WARMUP_TEMP_F:
            _LOGGER.debug(
                "Grill at %d°F, waiting for %d°F before setting target %d°F",
                status.grill_temp,
                GRILL_WARMUP_TEMP_F,
                self._pending_target_temp,
            )
            return

        # Grill is on and warm enough — send the temperature
        try:
            await self.client.async_set_grill_temperature(self._pending_target_temp)
            _LOGGER.info(
                "Grill warmed up to %d°F, applied pending target temperature %d°F",
                status.grill_temp,
                self._pending_target_temp,
            )
            self._pending_target_temp = None
        except GMGError as err:
            _LOGGER.error(
                "Failed to apply pending target temperature: %s",
                err,
            )