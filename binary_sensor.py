"""Binary sensor platform for GMG Grill (Green Mountain Grills) integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import GMGConfigEntry
from .const import CONF_NUM_PROBES, CONF_SERIAL, DOMAIN
from .coordinator import GMGCoordinator
from .gmg_api import GrillStatus


@dataclass(frozen=True, kw_only=True)
class GMGBinarySensorEntityDescription(BinarySensorEntityDescription):
    """Describes a GMG binary sensor entity."""

    value_fn: Callable[[GrillStatus], bool | None]


COMMON_BINARY_SENSORS: tuple[GMGBinarySensorEntityDescription, ...] = (
    GMGBinarySensorEntityDescription(
        key="low_pellet_alarm",
        translation_key="low_pellet_alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda s: s.low_pellet_alarm,
    ),
)

PROBE_1_BINARY_SENSORS: tuple[GMGBinarySensorEntityDescription, ...] = (
    GMGBinarySensorEntityDescription(
        key="probe_1_connected",
        translation_key="probe_1_connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value_fn=lambda s: s.probe1_connected,
    ),
)

PROBE_2_BINARY_SENSORS: tuple[GMGBinarySensorEntityDescription, ...] = (
    GMGBinarySensorEntityDescription(
        key="probe_2_connected",
        translation_key="probe_2_connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        value_fn=lambda s: s.probe2_connected,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: GMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up GMG binary sensor entities from a config entry."""
    coordinator = entry.runtime_data
    serial = entry.data.get(CONF_SERIAL, "unknown")
    num_probes = entry.data.get(CONF_NUM_PROBES, 1)

    entities: list[GMGBinarySensorEntity] = []

    # Common binary sensors
    for description in COMMON_BINARY_SENSORS:
        entities.append(GMGBinarySensorEntity(coordinator, serial, description))

    # Probe 1 binary sensors
    for description in PROBE_1_BINARY_SENSORS:
        entities.append(GMGBinarySensorEntity(coordinator, serial, description))

    # Probe 2 binary sensors (only if supported)
    if num_probes >= 2:
        for description in PROBE_2_BINARY_SENSORS:
            entities.append(GMGBinarySensorEntity(coordinator, serial, description))

    async_add_entities(entities)


class GMGBinarySensorEntity(CoordinatorEntity[GMGCoordinator], BinarySensorEntity):
    """Binary sensor entity for GMG grill."""

    entity_description: GMGBinarySensorEntityDescription
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GMGCoordinator,
        serial: str,
        description: GMGBinarySensorEntityDescription,
    ) -> None:
        """Initialize the binary sensor entity."""
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{serial}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
        )

    @property
    def is_on(self) -> bool | None:
        """Return True if the binary sensor is on."""
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)