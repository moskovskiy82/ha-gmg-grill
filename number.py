"""Number platform for GMG Grill (Green Mountain Grills) integration."""

from __future__ import annotations

import logging

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberMode,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import GMGConfigEntry
from .const import (
    CONF_NUM_PROBES,
    CONF_SERIAL,
    DOMAIN,
    MAX_PROBE_TEMP_F,
    MIN_PROBE_TEMP_F,
    GrillState,
)
from .coordinator import GMGCoordinator
from .gmg_api import GMGError

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up GMG number entities from a config entry."""
    coordinator = entry.runtime_data
    serial = entry.data.get(CONF_SERIAL, "unknown")

    # Only probe 1 target is supported by the grill protocol.
    # Probe 2 set command is not documented, so we don't create a non-functional entity.
    entities: list[GMGProbeTargetNumber] = [
        GMGProbeTargetNumber(coordinator, serial, probe_number=1),
    ]

    async_add_entities(entities)


class GMGProbeTargetNumber(CoordinatorEntity[GMGCoordinator], NumberEntity):
    """Number entity for setting probe target/alert temperature."""

    _attr_has_entity_name = True
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.FAHRENHEIT
    _attr_native_min_value = MIN_PROBE_TEMP_F
    _attr_native_max_value = MAX_PROBE_TEMP_F
    _attr_native_step = 1.0
    _attr_mode = NumberMode.BOX

    def __init__(
        self,
        coordinator: GMGCoordinator,
        serial: str,
        probe_number: int,
    ) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator)
        self._probe_number = probe_number
        self._attr_translation_key = f"probe_{probe_number}_target_temperature"
        self._attr_unique_id = f"{serial}_probe_{probe_number}_target_temp"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
        )

    @property
    def native_value(self) -> float | None:
        """Return the current probe target temperature."""
        if self.coordinator.data is None:
            return None
        if self._probe_number == 1:
            return float(self.coordinator.data.probe1_set_temp)
        return float(self.coordinator.data.probe2_set_temp)

    @property
    def available(self) -> bool:
        """Return True if entity is available (grill must be on)."""
        if not super().available or self.coordinator.data is None:
            return False
        return self.coordinator.data.grill_state != GrillState.OFF

    async def async_set_native_value(self, value: float) -> None:
        """Set the probe target temperature."""
        temp_f = int(round(value))

        if self.coordinator.data is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="status_unknown",
            )

        if self.coordinator.data.grill_state == GrillState.OFF:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="grill_off",
            )

        # Only probe 1 is supported via UF command
        # Probe 2 command is not documented in the protocol
        if self._probe_number != 1:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="probe2_not_supported",
            )

        try:
            await self.coordinator.client.async_set_probe_temperature(temp_f)
        except GMGError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        await self.coordinator.async_request_refresh()