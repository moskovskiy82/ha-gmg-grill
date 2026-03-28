"""Constants for the GMG Grill (Green Mountain Grills) integration."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from typing import Final

# Integration domain
DOMAIN: Final = "gmg_grill"

# Default connection parameters
DEFAULT_PORT: Final = 8080
DEFAULT_TIMEOUT: Final = 3.0
DEFAULT_RETRIES: Final = 3
DEFAULT_RETRY_DELAY: Final = 2.0
DEFAULT_SCAN_INTERVAL: Final = 30
OFFLINE_SCAN_INTERVAL: Final = 60
MAX_CONSECUTIVE_ERRORS: Final = 3

# Temperature limits (Fahrenheit — protocol native)
MIN_GRILL_TEMP_F: Final = 150
MAX_GRILL_TEMP_F: Final = 500
MIN_PROBE_TEMP_F: Final = 32
MAX_PROBE_TEMP_F: Final = 257
GRILL_WARMUP_TEMP_F: Final = 150

# Probe disconnected threshold
PROBE_DISCONNECTED_TEMP_F: Final = 557

# Low pellet alarm value
LOW_PELLET_ALARM_VALUE: Final = 128

# UDP Commands (ASCII)
CMD_GET_STATUS: Final = "UR001!"
CMD_POWER_ON: Final = "UK001!"
CMD_POWER_OFF: Final = "UK004!"
CMD_POWER_ON_COLD_SMOKE: Final = "UK002!"
CMD_GET_GRILL_ID: Final = "UL!"
CMD_GET_FIRMWARE: Final = "UN!"

# Command templates (temperature as 3-digit integer, zero-padded)
CMD_SET_GRILL_TEMP: Final = "UT{:03d}!"
CMD_SET_PROBE_TEMP: Final = "UF{:03d}!"

# Response validation
RESPONSE_OK: Final = "OK"
RESPONSE_PREFIX: Final = b"UR"

# Binary response byte positions
BYTE_PREFIX: Final = 0  # 2 bytes: "UR"
BYTE_GRILL_TEMP_LOW: Final = 2
BYTE_GRILL_TEMP_HIGH: Final = 3
BYTE_PROBE1_TEMP_LOW: Final = 4
BYTE_PROBE1_TEMP_HIGH: Final = 5
BYTE_GRILL_SET_TEMP_LOW: Final = 6
BYTE_GRILL_SET_TEMP_HIGH: Final = 7
BYTE_PROBE2_TEMP_LOW: Final = 16  # From original HA integration
BYTE_PROBE2_TEMP_HIGH: Final = 17
BYTE_PROBE2_SET_TEMP_LOW: Final = 18
BYTE_PROBE2_SET_TEMP_HIGH: Final = 19
BYTE_WARN_CODE: Final = 24
BYTE_PROBE1_SET_TEMP_LOW: Final = 28
BYTE_PROBE1_SET_TEMP_HIGH: Final = 29
BYTE_GRILL_STATE: Final = 30
BYTE_GRILL_MODE: Final = 31
BYTE_FIRE_STATE: Final = 32
BYTE_FIRE_STATE_PERCENT: Final = 33
BYTE_PROFILE_END: Final = 34
BYTE_GRILL_TYPE: Final = 35

# Low pellet alarm: detected via WarnCode.LOW_PELLET (128) at byte 24.
# The JS client checks hex positions 48-50 which map to byte 24-25 (warn_code area).

# Config flow
CONF_SERIAL: Final = "serial_number"
CONF_MODEL: Final = "model"
CONF_NUM_PROBES: Final = "num_probes"


class GrillModel(StrEnum):
    """Known GMG grill models."""

    TREK = "trek"
    DAVY_CROCKETT = "davy_crockett"
    DANIEL_BOONE = "daniel_boone"
    JIM_BOWIE = "jim_bowie"
    PEAK = "peak"
    OTHER = "other"


# Model to default probe count mapping
MODEL_PROBE_COUNT: Final[dict[str, int]] = {
    GrillModel.TREK: 1,
    GrillModel.DAVY_CROCKETT: 1,
    GrillModel.DANIEL_BOONE: 2,
    GrillModel.JIM_BOWIE: 2,
    GrillModel.PEAK: 2,
    GrillModel.OTHER: 1,
}


class GrillState(IntEnum):
    """Grill power/operation state."""

    OFF = 0
    ON = 1
    FAN = 2
    REMAIN = 3


class FireState(IntEnum):
    """Fire/ignition state."""

    DEFAULT = 0
    OFF = 1
    STARTUP = 2
    RUNNING = 3
    COOLDOWN = 4
    FAIL = 5


class WarnCode(IntEnum):
    """Warning/alarm codes."""

    NONE = 0
    FAN_OVERLOADED = 16
    AUGER_OVERLOADED = 32
    IGNITOR_OVERLOADED = 48
    BATTERY_LOW = 64
    FAN_DISCONNECTED = 80
    AUGER_DISCONNECTED = 96
    IGNITOR_DISCONNECTED = 112
    LOW_PELLET = 128


# Human-readable state mappings for enum sensors
GRILL_STATE_NAMES: Final[dict[int, str]] = {
    GrillState.OFF: "off",
    GrillState.ON: "on",
    GrillState.FAN: "fan",
    GrillState.REMAIN: "remain",
}

FIRE_STATE_NAMES: Final[dict[int, str]] = {
    FireState.DEFAULT: "default",
    FireState.OFF: "off",
    FireState.STARTUP: "startup",
    FireState.RUNNING: "running",
    FireState.COOLDOWN: "cooldown",
    FireState.FAIL: "fail",
}

WARN_CODE_NAMES: Final[dict[int, str]] = {
    WarnCode.NONE: "none",
    WarnCode.FAN_OVERLOADED: "fan_overloaded",
    WarnCode.AUGER_OVERLOADED: "auger_overloaded",
    WarnCode.IGNITOR_OVERLOADED: "ignitor_overloaded",
    WarnCode.BATTERY_LOW: "battery_low",
    WarnCode.FAN_DISCONNECTED: "fan_disconnected",
    WarnCode.AUGER_DISCONNECTED: "auger_disconnected",
    WarnCode.IGNITOR_DISCONNECTED: "ignitor_disconnected",
    WarnCode.LOW_PELLET: "low_pellet",
}