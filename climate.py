"""Climate platform for GMG Grill (Green Mountain Grills) integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACAction,
    HVACMode,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import GMGConfigEntry
from .const import (
    CONF_MODEL,
    CONF_SERIAL,
    DOMAIN,
    GRILL_WARMUP_TEMP_F,
    MAX_GRILL_TEMP_F,
    MIN_GRILL_TEMP_F,
    GrillState,
    FireState,
)
from .coordinator import GMGCoordinator
from .gmg_api import GMGError, GrillStatus

_LOGGER = logging.getLogger(__name__)

# Map GrillState to HVACMode
_STATE_TO_HVAC: dict[GrillState, HVACMode] = {
    GrillState.OFF: HVACMode.OFF,
    GrillState.ON: HVACMode.HEAT,
    GrillState.FAN: HVACMode.FAN_ONLY,
    GrillState.REMAIN: HVACMode.HEAT,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up GMG climate entity from a config entry."""
    coordinator = entry.runtime_data
    async_add_entities([GMGClimateEntity(coordinator, entry)])


class GMGClimateEntity(CoordinatorEntity[GMGCoordinator], ClimateEntity):
    """Climate entity representing the GMG grill."""

    _attr_has_entity_name = True
    _attr_name = None  # Primary entity — uses device name only → climate.gmg_grill
    _attr_temperature_unit = UnitOfTemperature.FAHRENHEIT
    _attr_target_temperature_step = 5.0
    _attr_min_temp = MIN_GRILL_TEMP_F
    _attr_max_temp = MAX_GRILL_TEMP_F
    _attr_hvac_modes = [HVACMode.OFF, HVACMode.HEAT, HVACMode.FAN_ONLY]
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(
        self,
        coordinator: GMGCoordinator,
        entry: GMGConfigEntry,
    ) -> None:
        """Initialize the climate entity."""
        super().__init__(coordinator)

        serial = entry.data.get(CONF_SERIAL, "unknown")
        model = entry.data.get(CONF_MODEL, "grill")

        self._attr_unique_id = f"{serial}_climate"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
            name="GMG Grill",
            manufacturer="Green Mountain Grills",
            model=model.replace("_", " ").title(),
            serial_number=serial,
        )

    @property
    def _status(self) -> GrillStatus | None:
        """Return current grill status from coordinator."""
        return self.coordinator.data

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return super().available and self._status is not None

    @property
    def current_temperature(self) -> float | None:
        """Return the current grill temperature."""
        if self._status is None:
            return None
        return float(self._status.grill_temp)

    @property
    def target_temperature(self) -> float | None:
        """Return the target temperature.

        Shows pending temperature if one is queued.
        """
        # Show pending temp if we have one queued
        pending = self.coordinator.pending_target_temp
        if pending is not None:
            return float(pending)

        if self._status is None:
            return None
        if self._status.grill_state == GrillState.OFF:
            return None
        return float(self._status.grill_set_temp)

    @property
    def hvac_mode(self) -> HVACMode | None:
        """Return the current HVAC mode."""
        if self._status is None:
            return None
        return _STATE_TO_HVAC.get(self._status.grill_state, HVACMode.OFF)

    @property
    def hvac_action(self) -> HVACAction | None:
        """Return the current HVAC action for more detail."""
        if self._status is None:
            return None
        if self._status.grill_state == GrillState.OFF:
            return HVACAction.OFF
        if self._status.fire_state == FireState.STARTUP:
            return HVACAction.PREHEATING
        if self._status.fire_state == FireState.COOLDOWN:
            return HVACAction.IDLE
        if self._status.grill_state == GrillState.FAN:
            return HVACAction.FAN
        return HVACAction.HEATING

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set new HVAC mode."""
        if hvac_mode == HVACMode.OFF:
            await self.async_turn_off()
        elif hvac_mode == HVACMode.HEAT:
            await self.async_turn_on()
        elif hvac_mode == HVACMode.FAN_ONLY:
            await self._async_start_cold_smoke()

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set new target temperature with safety checks."""
        temperature = kwargs.get("temperature")
        if temperature is None:
            return

        temp_f = int(round(temperature))

        if self._status is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="status_unknown",
            )

        # Safety: don't set temp if grill is off
        if self._status.grill_state == GrillState.OFF:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="grill_off",
            )

        # Safety: if grill is warming up, queue the temperature
        if (
            self._status.grill_temp < GRILL_WARMUP_TEMP_F
            or self._status.fire_state == FireState.STARTUP
        ):
            self.coordinator.set_pending_target_temp(temp_f)
            _LOGGER.info(
                "Grill is warming up (%d°F). Target %d°F will be set when ready.",
                self._status.grill_temp,
                temp_f,
            )
            self.async_write_ha_state()
            return

        # Grill is ready — send temperature directly
        try:
            await self.coordinator.client.async_set_grill_temperature(temp_f)
            self.coordinator.clear_pending_target_temp()
        except GMGError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        await self.coordinator.async_request_refresh()

    async def async_turn_on(self) -> None:
        """Turn on the grill (heat mode)."""
        if self._status and self._status.grill_state == GrillState.ON:
            return  # Already on, nothing to do

        if self._status and self._status.grill_state == GrillState.FAN:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="fan_mode_active",
            )

        try:
            await self.coordinator.client.async_power_on()
        except GMGError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        await self.coordinator.async_request_refresh()

    async def async_turn_off(self) -> None:
        """Turn off the grill."""
        self.coordinator.clear_pending_target_temp()

        try:
            await self.coordinator.client.async_power_off()
        except GMGError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        await self.coordinator.async_request_refresh()

    async def _async_start_cold_smoke(self) -> None:
        """Start cold smoke (fan only) mode."""
        if self._status and self._status.is_on:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="grill_on",
            )

        try:
            await self.coordinator.client.async_power_on_cold_smoke()
        except GMGError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        await self.coordinator.async_request_refresh()