> 🤖 This integration was written by AI (Claude Opus 4.6) / Эта интеграция написана ИИ (Claude Opus 4.6)

# GMG Grill — Home Assistant Integration

Custom integration for controlling and monitoring **Green Mountain Grills** via local WiFi (UDP protocol). No cloud, no internet — everything works locally.

## Features

- **Climate entity** — control grill temperature, power on/off, cold smoke mode
- **Temperature sensors** — food probe temperatures (1 or 2 probes depending on model)
- **Status sensors** — fire state, grill state, warnings
- **Binary sensors** — low pellet alarm, probe connectivity
- **Probe target temperature** — set food probe alert temperature
- **Safe temperature queuing** — set target during warmup, applied automatically when ready
- **Graceful offline handling** — grill shows as "unavailable" when powered off

## Supported Models

Trek · Davy Crockett · Daniel Boone · Jim Bowie · Peak · Other GMG WiFi grills

## Installation

Copy the `gmg_grill` folder to `custom_components/` in your Home Assistant config directory:

```
config/
└── custom_components/
    └── gmg_grill/
        ├── __init__.py
        ├── manifest.json
        └── ... (all files from this repo)
```

Restart Home Assistant.

## Configuration

1. **Settings** → **Devices & Services** → **Add Integration**
2. Search for **GMG Grill**
3. Enter your grill's IP address
4. Select model and number of probes

> **Tip:** Assign a static IP to your grill in your router settings.

## Entities

| Entity | Type | Description |
|--------|------|-------------|
| Grill | Climate | Temperature control, power on/off, cold smoke |
| Probe 1/2 Temperature | Sensor | Food probe temperature |
| Fire State | Sensor | Startup / Running / Cooldown / Failed |
| Grill State | Sensor | Off / On / Fan / Remaining |
| Warning | Sensor | Low pellet, fan/auger/ignitor issues |
| Low Pellet Alarm | Binary Sensor | Pellet level is low |
| Probe Connected | Binary Sensor | Food probe plugged in |
| Probe 1 Target | Number | Food probe alert temperature |

## Technical Details

- **Protocol:** UDP port 8080
- **Communication:** Local network only
- **Polling:** 30s (60s when offline)
- **Temperature:** Fahrenheit internally, HA converts to your unit

## Credits

- [jwhitby91/gmg_home_assistant](https://github.com/jwhitby91/gmg_home_assistant) — original integration
- [phurth/gmg_ha_modernized](https://github.com/phurth/gmg_ha_modernized) — modernized fork
- [Aenima4six2/gmg](https://github.com/Aenima4six2/gmg) — protocol docs & emulator

---

# GMG Grill — Интеграция для Home Assistant

Интеграция для управления и мониторинга грилей **Green Mountain Grills** через локальный WiFi (UDP протокол). Без облака, без интернета — всё работает локально.

## Возможности

- **Climate-сущность** — управление температурой гриля, включение/выключение, режим холодного копчения
- **Датчики температуры** — температура пищевых зондов (1 или 2 в зависимости от модели)
- **Датчики состояния** — состояние огня, состояние гриля, предупреждения
- **Бинарные датчики** — сигнал о низком уровне пеллет, подключение зондов
- **Целевая температура зонда** — установка температуры оповещения для пищевого зонда
- **Безопасная очередь температуры** — установка температуры во время прогрева, применяется автоматически
- **Корректная работа офлайн** — гриль показывается как «недоступен» когда выключен

## Поддерживаемые модели

Trek · Davy Crockett · Daniel Boone · Jim Bowie · Peak · Другие GMG грили с WiFi

## Установка

Скопируйте папку `gmg_grill` в `custom_components/` в директории конфигурации Home Assistant:

```
config/
└── custom_components/
    └── gmg_grill/
        ├── __init__.py
        ├── manifest.json
        └── ... (все файлы из этого репозитория)
```

Перезапустите Home Assistant.

## Настройка

1. **Настройки** → **Устройства и службы** → **Добавить интеграцию**
2. Найдите **GMG Grill**
3. Введите IP-адрес гриля
4. Выберите модель и количество зондов

> **Совет:** Назначьте статический IP грилю в настройках роутера.

## Сущности

| Сущность | Тип | Описание |
|----------|-----|----------|
| Grill | Climate | Управление температурой, вкл/выкл, холодное копчение |
| Probe 1/2 Temperature | Sensor | Температура пищевого зонда |
| Fire State | Sensor | Запуск / Работа / Остывание / Ошибка |
| Grill State | Sensor | Выкл / Вкл / Вентилятор / Остаток |
| Warning | Sensor | Мало пеллет, проблемы с вентилятором/шнеком/поджигом |
| Low Pellet Alarm | Binary Sensor | Низкий уровень пеллет |
| Probe Connected | Binary Sensor | Пищевой зонд подключен |
| Probe 1 Target | Number | Целевая температура зонда |

## Технические детали

- **Протокол:** UDP порт 8080
- **Связь:** Только локальная сеть
- **Опрос:** 30 сек (60 сек когда гриль офлайн)
- **Температура:** Фаренгейт внутри, HA конвертирует в вашу систему единиц

## Устранение неполадок

### Гриль показывается как «Недоступен»
Это нормально когда гриль выключен. Сущности автоматически станут доступны когда гриль включится.

### Не удаётся подключиться при настройке
1. Убедитесь что гриль включён
2. Убедитесь что гриль подключён к WiFi
3. Проверьте правильность IP-адреса
4. Убедитесь что UDP порт 8080 не заблокирован файрволом
5. Если HA в Docker — убедитесь что контейнер имеет доступ к сети гриля (`network_mode: host`)