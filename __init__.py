"""The GMG Grill (Green Mountain Grills) integration."""

from __future__ import annotations

import logging
from typing import TypeAlias

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant

from .const import CONF_NUM_PROBES, CONF_SERIAL, DEFAULT_PORT, DOMAIN
from .coordinator import GMGCoordinator
from .gmg_api import GMGClient

_LOGGER = logging.getLogger(__name__)

# Typed config entry alias
GMGConfigEntry: TypeAlias = ConfigEntry[GMGCoordinator]

# All platforms this integration provides
PLATFORMS: list[Platform] = [
    Platform.CLIMATE,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
]


async def async_setup_entry(hass: HomeAssistant, entry: GMGConfigEntry) -> bool:
    """Set up GMG from a config entry."""
    host = entry.data[CONF_HOST]
    port = entry.data.get(CONF_PORT, DEFAULT_PORT)
    serial_number = entry.data.get(CONF_SERIAL, "unknown")

    _LOGGER.debug("Setting up GMG grill at %s:%s (serial: %s)", host, port, serial_number)

    # Create API client
    client = GMGClient(host=host, port=port)

    # Create coordinator
    coordinator = GMGCoordinator(
        hass=hass,
        client=client,
        serial_number=serial_number,
        config_entry=entry,
    )

    # Fetch initial data — if grill is offline, this will raise
    # ConfigEntryNotReady and HA will retry automatically
    await coordinator.async_config_entry_first_refresh()

    # Store coordinator in runtime_data
    entry.runtime_data = coordinator

    # Forward setup to all platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: GMGConfigEntry) -> bool:
    """Unload a GMG config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)