# QA Testing Checklist — GMG Grill Integration

## Changes Made

### 1. Removed warmup temperature threshold blocking (CRITICAL FIX)

**Files:** `climate.py`, `coordinator.py`, `const.py`

**Problem:** The integration waited for grill temperature to reach 150°F (`GRILL_WARMUP_TEMP_F`) AND `fire_state != STARTUP` before sending the user's target temperature. The grill firmware sets its own initial target to 150°F during startup. Once the grill reached ~150°F, it would stabilize there because the user's desired temperature was never sent — the condition was too restrictive.

**Evidence from DB:** The grill stayed in `fire_state=startup` the entire session (never transitioned to `running`), so the pending temperature was never applied automatically.

**Root cause analysis:** The original GMG library ([github.com/Aenima4six2/gmg](https://github.com/Aenima4six2/gmg)) has **NO warmup/startup protection at all**. It simply checks `grill_state == ON` and sends the temperature command immediately. The grill firmware handles the startup sequence internally and accepts temperature commands at any point when ON.

**Fix:** Removed the warmup queuing logic. Temperature commands are now sent directly when `grill_state == ON`, matching the original library behavior. The pending temp mechanism is kept only for the edge case where the user sets a temperature before the next status poll confirms the grill is ON.

**Removed constant:** `GRILL_WARMUP_TEMP_F = 150` from `const.py` (no longer used).

### 2. Fixed PEP 695 type alias syntax

**File:** `__init__.py`

**Problem:** Line 18 used `type GMGConfigEntry = ConfigEntry[GMGCoordinator]` (PEP 695 syntax, Python 3.12+). While HA 2026.2.2 runs Python 3.13 in the container, this syntax fails with local Python 3.10 linting and is less portable.

**Fix:** Changed to `GMGConfigEntry: TypeAlias = ConfigEntry[GMGCoordinator]` which works on Python 3.10+.

### 3. Changed short response error type

**File:** `gmg_api.py`

**Problem:** When the grill sends a truncated UDP response (24 bytes instead of 36), the code raised `GMGCommandError`. This was treated as a permanent error by the coordinator, making the entity unavailable immediately.

**Evidence from logs:**
```
2026-03-28 19:42:25.857 ERROR: Status response too short: 24 bytes (expected >= 36)
```
This caused the entity to go `unavailable` at 19:42:25 (confirmed in DB).

**Fix:** Changed to `GMGConnectionError` so the coordinator's retry/backoff logic handles it properly (treats it as a transient communication issue).

**NOTE:** The retry happens at the coordinator level (next poll cycle), not within `_send_command`. This means a single short response will still cause one `UpdateFailed`, but the next poll will retry normally instead of treating it as a fatal error.

---

## QA Test Scenarios

### Scenario 1: Set temperature during startup
1. Turn on the grill via HA (HVAC mode → Heat)
2. Immediately set target temperature to 230°F (110°C)
3. **Expected:** Temperature command is sent directly to the grill
4. **Expected:** Grill should start heating toward 230°F after completing its startup sequence
5. **Verify:** The `grill_set_temp` in the status should show 230°F (not stuck at 150°F)

### Scenario 2: Set temperature when grill is already running
1. Wait for grill to be in `fire_state=running`
2. Set target temperature to 300°F
3. **Expected:** Temperature is applied immediately
4. **Verify:** `grill_set_temp` updates to 300°F

### Scenario 3: Set temperature when grill is off
1. With grill OFF, try to set temperature
2. **Expected:** Error message "Cannot set temperature when grill is off"

### Scenario 4: Short UDP response handling
1. This is hard to reproduce manually — happens when grill sends truncated response
2. **Expected:** Entity goes unavailable briefly, then recovers on next poll
3. **Verify:** No permanent "command error" in logs, just connection warning

### Scenario 5: Power on → set temp → verify
1. Power on grill
2. Set temperature to 250°F
3. Monitor `fire_state` sensor transitions: should go `default → startup → running`
4. Monitor `grill_set_temp`: should show 250°F throughout (not 150°F)
5. Monitor `current_temperature`: should rise toward 250°F

---

## Known Issues (Not Fixed)

### Entity naming with Russian locale
Entity IDs are auto-generated from Russian translated names, resulting in:
- `sensor.gmg_grill` (fire_state — "Состояние огня")
- `sensor.gmg_grill_2` (fire_state_percent)
- `sensor.gmg_grill_3` (grill_state)
- `sensor.gmg_grill_4` (warning)

These should ideally be `sensor.gmg_grill_fire_state`, etc. This is a cosmetic issue — entities work correctly but have ugly IDs. Fix would require changes to entity ID generation strategy.

### fire_state never reaches RUNNING
In the test session, `fire_state` went `startup → cooldown` without ever reaching `running`. This could be:
- Normal if the grill was turned off before completing startup
- A protocol parsing issue if the grill sends different fire_state values than expected
- **Needs more testing** with a full startup-to-running cycle

### Emulator doesn't set fire_state
The reference emulator (`GrillInfoResponse.cs`) doesn't set `fire_state` in responses (defaults to 0 = DEFAULT). This means fire_state behavior is only observable on real hardware.

---

## QA Code Review Results (2026-03-28)

### Changes Verification

| # | Change | Files | Verdict | Notes |
|---|--------|-------|---------|-------|
| 1 | Removed warmup temp threshold blocking | `climate.py`, `coordinator.py`, `const.py` | ✅ VERIFIED | `async_set_temperature()` sends directly when `grill_state != OFF`. No fire_state/warmup checks. `GRILL_WARMUP_TEMP_F` absent from `const.py`. |
| 2 | Fixed PEP 695 type alias syntax | `__init__.py` | ✅ VERIFIED | Line 19 uses `GMGConfigEntry: TypeAlias = ConfigEntry[GMGCoordinator]` with `from typing import TypeAlias`. Python 3.10+ compatible. |
| 3 | Changed short response error type | `gmg_api.py` | ✅ VERIFIED | `_parse_status()` raises `GMGConnectionError` for `len(data) < 36`. Coordinator catches it via retry/backoff logic. |

### Bugs Found

#### 🔴 BUG-1: `set_pending_target_temp()` is dead code — never called (MEDIUM)

**Location:** `coordinator.py:48-56` defines `set_pending_target_temp()`, but NO file ever calls it.

**Impact:** The pending temperature mechanism described in Change 1 ("kept only for the edge case where the user sets a temperature before the next status poll confirms the grill is ON") **cannot be triggered**. If a user powers on the grill and immediately sets a temperature before the next poll confirms `grill_state=ON`, they will get a `ServiceValidationError("grill_off")` instead of the temperature being queued.

**Reproduction:** Power on grill → immediately set temperature (before 30s poll interval) → error.

**Fix required:** In `climate.py:async_set_temperature()`, when `grill_state == OFF` but the grill was just powered on, call `self.coordinator.set_pending_target_temp(temp_f)` instead of raising an error. Alternatively, add a combined "power on + set temp" flow in `async_set_hvac_mode()`.

#### 🔴 BUG-2: No server-side temperature bounds validation in API client (LOW)

**Location:** `gmg_api.py:292-296` (`async_set_grill_temperature()`) and `gmg_api.py:298-302` (`async_set_probe_temperature()`) accept any `int` without range checking.

**Impact:** Mitigated by UI limits (`MIN_GRILL_TEMP_F=150`, `MAX_GRILL_TEMP_F=500`), but if the API client is called programmatically (e.g., from an automation or service call with raw values), invalid temperatures could be sent to the grill. The `CMD_SET_GRILL_TEMP = "UT{:03d}!"` format would also produce 4+ digit strings for values > 999.

**Fix required:** Add `if not (MIN_GRILL_TEMP_F <= temp_f <= MAX_GRILL_TEMP_F): raise GMGCommandError(...)` in `async_set_grill_temperature()`. Same for probe temp.

### Code Quality Issues

| # | Severity | Location | Issue |
|---|----------|----------|-------|
| CQ-1 | 🟡 LOW | `gmg_api.py:202` | `_safe_enum()` missing type hints for `default` param and return type |
| CQ-2 | 🟡 LOW | `number.py:21` | `CONF_NUM_PROBES` imported but unused |
| CQ-3 | 🟡 LOW | `strings.json:63-66` | `entity.climate.grill.name` defined but unused — climate entity has `_attr_name = None` and no `translation_key` |
| CQ-4 | 🟢 INFO | `gmg_api.py:131-144` | Blocking UDP socket in executor thread pool — works for single grill, consider `asyncio.DatagramProtocol` for scalability |

### Test Scenario Validation

| Scenario | Code Path | Verdict | Notes |
|---|---|---|---|
| 1: Set temp during startup | `climate.py:176-185` — checks `grill_state == OFF` only | ✅ PASS | Works if grill reports `grill_state=ON` during startup |
| 2: Set temp when running | Same path, no fire_state check | ✅ PASS | |
| 3: Set temp when off | `climate.py:176-180` — raises `ServiceValidationError` | ✅ PASS | |
| 4: Short UDP response | `gmg_api.py:217-222` → `GMGConnectionError` → `coordinator.py:75-96` → `UpdateFailed` | ✅ PASS | Recovers on next poll |
| 5: Power on → set temp → verify | Race condition: poll may not yet show `grill_state=ON` | 🔴 FAIL | See BUG-1: `set_pending_target_temp()` is never called, so immediate temp set after power-on fails with error |

### Recommended Fixes (Priority Order)

1. **P0 — Wire up `set_pending_target_temp()`** in `climate.py` to handle the power-on → immediate set temp race condition (BUG-1)
2. **P1 — Add temperature bounds validation** in `gmg_api.py` API methods (BUG-2)
3. **P2 — Fix code quality issues** CQ-1 through CQ-3
4. **P3 — Consider async UDP** for future scalability (CQ-4)