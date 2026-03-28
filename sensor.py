"""Sensor platform for GMG Grill (Green Mountain Grills) integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import GMGConfigEntry
from .const import (
    CONF_NUM_PROBES,
    CONF_SERIAL,
    DOMAIN,
    FIRE_STATE_NAMES,
    GRILL_STATE_NAMES,
    WARN_CODE_NAMES,
)
from .coordinator import GMGCoordinator
from .gmg_api import GrillStatus


@dataclass(frozen=True, kw_only=True)
class GMGSensorEntityDescription(SensorEntityDescription):
    """Describes a GMG sensor entity."""

    value_fn: Callable[[GrillStatus], str | int | float | None]
    available_fn: Callable[[GrillStatus], bool] = lambda _: True


PROBE_1_SENSORS: tuple[GMGSensorEntityDescription, ...] = (
    GMGSensorEntityDescription(
        key="probe_1_temperature",
        translation_key="probe_1_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        suggested_display_precision=0,
        value_fn=lambda s: s.probe1_temp,
        available_fn=lambda s: s.probe1_connected,
    ),
)

PROBE_2_SENSORS: tuple[GMGSensorEntityDescription, ...] = (
    GMGSensorEntityDescription(
        key="probe_2_temperature",
        translation_key="probe_2_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.FAHRENHEIT,
        suggested_display_precision=0,
        value_fn=lambda s: s.probe2_temp,
        available_fn=lambda s: s.probe2_connected,
    ),
)

COMMON_SENSORS: tuple[GMGSensorEntityDescription, ...] = (
    GMGSensorEntityDescription(
        key="fire_state",
        translation_key="fire_state",
        device_class=SensorDeviceClass.ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        options=list(FIRE_STATE_NAMES.values()),
        value_fn=lambda s: FIRE_STATE_NAMES.get(s.fire_state, "unknown"),
    ),
    GMGSensorEntityDescription(
        key="fire_state_percent",
        translation_key="fire_state_percent",
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda s: s.fire_state_percent,
    ),
    GMGSensorEntityDescription(
        key="grill_state",
        translation_key="grill_state",
        device_class=SensorDeviceClass.ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        options=list(GRILL_STATE_NAMES.values()),
        value_fn=lambda s: GRILL_STATE_NAMES.get(s.grill_state, "unknown"),
    ),
    GMGSensorEntityDescription(
        key="warning",
        translation_key="warning",
        device_class=SensorDeviceClass.ENUM,
        entity_category=EntityCategory.DIAGNOSTIC,
        options=list(WARN_CODE_NAMES.values()),
        value_fn=lambda s: WARN_CODE_NAMES.get(s.warn_code, "unknown"),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up GMG sensor entities from a config entry."""
    coordinator = entry.runtime_data
    serial = entry.data.get(CONF_SERIAL, "unknown")
    num_probes = entry.data.get(CONF_NUM_PROBES, 1)

    entities: list[GMGSensorEntity] = []

    # Common sensors (always present)
    for description in COMMON_SENSORS:
        entities.append(GMGSensorEntity(coordinator, serial, description))

    # Probe 1 sensors (always present)
    for description in PROBE_1_SENSORS:
        entities.append(GMGSensorEntity(coordinator, serial, description))

    # Probe 2 sensors (only if grill supports 2 probes)
    if num_probes >= 2:
        for description in PROBE_2_SENSORS:
            entities.append(GMGSensorEntity(coordinator, serial, description))

    async_add_entities(entities)


class GMGSensorEntity(CoordinatorEntity[GMGCoordinator], SensorEntity):
    """Sensor entity for GMG grill data."""

    entity_description: GMGSensorEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GMGCoordinator,
        serial: str,
        description: GMGSensorEntityDescription,
    ) -> None:
        """Initialize the sensor entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{serial}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
        )

    @property
    def native_value(self) -> str | int | float | None:
        """Return the sensor value."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        if not super().available or self.coordinator.data is None:
            return False
        return self.entity_description.available_fn(self.coordinator.data)