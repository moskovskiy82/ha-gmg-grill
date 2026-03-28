"""Config flow for GMG Grill (Green Mountain Grills) integration."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT

from .const import (
    CONF_MODEL,
    CONF_NUM_PROBES,
    CONF_SERIAL,
    DEFAULT_PORT,
    DOMAIN,
    MODEL_PROBE_COUNT,
    GrillModel,
)
from .gmg_api import GMGClient, GMGConnectionError

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
    }
)

STEP_MODEL_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_MODEL, default=GrillModel.TREK): vol.In(
            {
                GrillModel.TREK: "Trek",
                GrillModel.DAVY_CROCKETT: "Davy Crockett",
                GrillModel.DANIEL_BOONE: "Daniel Boone",
                GrillModel.JIM_BOWIE: "Jim Bowie",
                GrillModel.PEAK: "Peak",
                GrillModel.OTHER: "Other",
            }
        ),
        vol.Required(CONF_NUM_PROBES, default=1): vol.In({1: "1", 2: "2"}),
    }
)


class GMGConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for GMG."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the config flow."""
        self._host: str = ""
        self._port: int = DEFAULT_PORT
        self._serial: str = ""
        self._model: str = GrillModel.TREK
        self._num_probes: int = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step — enter grill IP address."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self._host = user_input[CONF_HOST]
            self._port = user_input.get(CONF_PORT, DEFAULT_PORT)

            # Try to connect and get grill ID
            client = GMGClient(host=self._host, port=self._port)
            try:
                self._serial = await client.async_test_connection()
            except GMGConnectionError:
                _LOGGER.debug(
                    "Could not connect to grill at %s:%s",
                    self._host,
                    self._port,
                )
                errors["base"] = "cannot_connect"
                return self.async_show_form(
                    step_id="user",
                    data_schema=STEP_USER_DATA_SCHEMA,
                    errors=errors,
                    description_placeholders={"host": self._host},
                )
            except Exception:
                _LOGGER.exception("Unexpected error during connection test")
                errors["base"] = "unknown"
                return self.async_show_form(
                    step_id="user",
                    data_schema=STEP_USER_DATA_SCHEMA,
                    errors=errors,
                )

            # Check if already configured
            if self._serial:
                await self.async_set_unique_id(self._serial)
                self._abort_if_unique_id_configured()

            # Proceed to model selection
            return await self.async_step_model()

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
        )

    async def async_step_model(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle model selection step."""
        if user_input is not None:
            self._model = user_input[CONF_MODEL]
            self._num_probes = user_input[CONF_NUM_PROBES]

            return self.async_create_entry(
                title="GMG Grill",
                data={
                    CONF_HOST: self._host,
                    CONF_PORT: self._port,
                    CONF_SERIAL: self._serial,
                    CONF_MODEL: self._model,
                    CONF_NUM_PROBES: self._num_probes,
                },
            )

        # Pre-select probe count based on model
        return self.async_show_form(
            step_id="model",
            data_schema=STEP_MODEL_DATA_SCHEMA,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle reconfiguration (e.g., IP address change)."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            port = user_input.get(CONF_PORT, DEFAULT_PORT)

            # Test new connection
            client = GMGClient(host=host, port=port)
            try:
                serial = await client.async_test_connection()
            except GMGConnectionError:
                errors["base"] = "cannot_connect"
                return self.async_show_form(
                    step_id="reconfigure",
                    data_schema=STEP_USER_DATA_SCHEMA,
                    errors=errors,
                )
            except Exception:
                _LOGGER.exception("Unexpected error during reconfigure")
                errors["base"] = "unknown"
                return self.async_show_form(
                    step_id="reconfigure",
                    data_schema=STEP_USER_DATA_SCHEMA,
                    errors=errors,
                )

            # Verify the unique_id matches the existing entry
            if serial:
                await self.async_set_unique_id(serial)
                self._abort_if_unique_id_mismatch()

            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(),
                data_updates={CONF_HOST: host, CONF_PORT: port},
            )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=STEP_USER_DATA_SCHEMA,
        )