# GMG Grill — Home Assistant Integration

Custom integration for controlling and monitoring Green Mountain Grills via local WiFi (UDP protocol).

## Features

- **Climate entity** — control grill temperature, power on/off, cold smoke mode
- **Temperature sensors** — food probe temperatures (1 or 2 probes depending on model)
- **Status sensors** — fire state, grill state, warnings
- **Binary sensors** — low pellet alarm, probe connectivity
- **Probe target temperature** — set food probe alert temperature
- **Safe temperature queuing** — set target temperature during warmup, applied automatically when grill is ready
- **Graceful offline handling** — grill shows as "unavailable" when powered off, no error spam

## Supported Models

- Trek
- Davy Crockett
- Daniel Boone
- Jim Bowie
- Peak
- Other GMG WiFi-enabled grills

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click "Integrations" → "Custom repositories"
3. Add `https://github.com/moskovskiy82/ha-gmg-grill` and select "Integration"
4. Install "GMG Grill"
5. Restart Home Assistant

### Manual

1. Copy the `custom_components/gmg_grill` folder to your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

## Configuration

1. Go to **Settings** → **Devices & Services** → **Add Integration**
2. Search for "GMG Grill"
3. Enter your grill's IP address (make sure the grill is powered on and connected to WiFi)
4. Select your grill model and number of probes
5. Done!

### Finding Your Grill's IP Address

Check your router's DHCP client list or the GMG mobile app for the grill's IP address. It's recommended to assign a static IP to your grill in your router settings.

## Entities

### Climate: Grill

The main control entity. Supports:

| HVAC Mode | Description |
|-----------|-------------|
| **Heat** | Normal cooking mode — set target temperature |
| **Fan Only** | Cold smoke mode — fan runs without heating |
| **Off** | Grill powered off |

**Temperature range:** 150°F — 500°F (66°C — 260°C)

**Smart warmup:** If you set a target temperature while the grill is warming up (below 150°F), the temperature is queued and automatically applied when the grill reaches operating temperature.

### Sensors

| Sensor | Description |
|--------|-------------|
| Probe 1 Temperature | Food probe temperature (unavailable when probe disconnected) |
| Probe 2 Temperature | Second food probe (if supported by model) |
| Fire State | Idle / Starting up / Running / Cooling down / Failed |
| Grill State | Off / On / Fan mode / Remaining |
| Warning | None / Low pellet / Fan overloaded / etc. |
| Fire Intensity | Fire state percentage (disabled by default) |

### Binary Sensors

| Sensor | Description |
|--------|-------------|
| Low Pellet Alarm | Pellet level is low |
| Probe 1 Connected | Food probe 1 is plugged in |
| Probe 2 Connected | Food probe 2 is plugged in (if supported) |

### Number

| Entity | Description |
|--------|-------------|
| Probe 1 Target Temperature | Set the food probe alert temperature on the grill |

## Automation Examples

### Auto-shutdown when food is ready

```yaml
automation:
  - alias: "Grill: Food is ready"
    trigger:
      - platform: numeric_state
        entity_id: sensor.gmg_grill_probe_1_temperature
        above: 74  # 165°F in Celsius
    condition:
      - condition: state
        entity_id: climate.gmg_grill
        state: "heat"
    action:
      - action: climate.turn_off
        target:
          entity_id: climate.gmg_grill
      - action: notify.mobile_app_your_phone
        data:
          title: "🥩 Food is ready!"
          message: >
            Probe temperature reached
            {{ states('sensor.gmg_grill_probe_1_temperature') }}°C
```

### Low pellet notification

```yaml
automation:
  - alias: "Grill: Low pellet warning"
    trigger:
      - platform: state
        entity_id: binary_sensor.gmg_grill_low_pellet_alarm
        to: "on"
    action:
      - action: notify.mobile_app_your_phone
        data:
          title: "⚠️ Low pellets!"
          message: "Your grill is running low on pellets. Refill soon."
```

### Start grill and set temperature

```yaml
script:
  start_grill:
    alias: "Start grill at 225°F"
    sequence:
      - action: climate.set_hvac_mode
        target:
          entity_id: climate.gmg_grill
        data:
          hvac_mode: "heat"
      - action: climate.set_temperature
        target:
          entity_id: climate.gmg_grill
        data:
          temperature: 107  # 225°F in Celsius
```

## Technical Details

- **Protocol:** UDP on port 8080
- **Communication:** Local network only (no cloud)
- **Polling interval:** 30 seconds (60 seconds when grill is offline)
- **Temperature unit:** Fahrenheit internally, HA converts to your preferred unit

## Testing with Emulator

You can test without a physical grill using the [GMG Emulator](https://github.com/Aenima4six2/gmg):

```bash
git clone https://github.com/Aenima4six2/gmg
cd gmg
docker compose up --build
# Emulator runs on UDP port 8080
```

Then configure the integration with the emulator's IP address.

## Troubleshooting

### Grill shows as "Unavailable"

This is normal when the grill is powered off. Entities will automatically become available when the grill is turned on and connected to WiFi.

### Cannot connect during setup

1. Make sure the grill is powered on
2. Make sure the grill is connected to your WiFi network
3. Check that the IP address is correct
4. Ensure UDP port 8080 is not blocked by your firewall
5. If running HA in Docker, ensure the container can reach the grill's network (use `network_mode: host` or proper network configuration)

### Temperature shows in wrong unit

The integration reports temperatures in Fahrenheit (the grill's native unit). Home Assistant automatically converts to your preferred unit system. Check **Settings** → **General** → **Unit System**.

## Credits

- Original integration: [jwhitby91/gmg_home_assistant](https://github.com/jwhitby91/gmg_home_assistant)
- Modernized fork: [phurth/gmg_ha_modernized](https://github.com/phurth/gmg_ha_modernized)
- Protocol documentation: [Aenima4six2/gmg](https://github.com/Aenima4six2/gmg)