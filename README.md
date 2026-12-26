# ESPHome DFRobot SEN0677 AI Vision Sensor Component

An ESPHome external component for the [DFRobot SEN0677](https://www.dfrobot.com/product-2762.html) AI Binocular Vision Sensor, enabling **face recognition**, **palm vein recognition**, and **QR code scanning** over UART.

The UART protocol was reverse-engineered from the [DFRobot_AI10 Arduino library](https://github.com/DFRobot/DFRobot_AI10) source code (MIT License).

The repository also contains a complete **access panel** built on top of it: face, palm and fingerprint at the door, with people, enrollment, permissions and history managed from a Home Assistant card.

| People | Enrollment | History |
|---|---|---|
| ![People](docs/people.png) | ![Enrollment](docs/enroll.png) | ![History](docs/history.png) |

- [Access panel](#access-panel) — the finished solution for Home Assistant
- [Sensor component](#sensor-component) — only the SEN0677 in your own ESPHome configuration

# Access panel

- **People instead of UIDs.** A person can have several faces, palms and fingers.
- **Enrollment from the card**, with live feedback from the sensor: come closer, hold still, lift the finger, done.
- **Permissions.** Switch a person off, limit access to a period (guests) or to weekly time windows (cleaning on Tuesdays from 8 to 12).
- **History** of who was let in, who was denied and why, and how often somebody unknown was at the door. The last 1000 visits are kept, independent of the recorder.
- **Safe by default.** Whatever is stored on a sensor but not assigned to a person is denied. Only administrators can see and change people.

## 1. Firmware

[example-access-panel.yaml](example-access-panel.yaml) is a complete configuration. The packages do the work, you add the pins:

```yaml
external_components:
  - source: github://BobMcGlobus/esphome-dfrobot-ai10@main

packages:
  access_panel:
    url: https://github.com/BobMcGlobus/esphome-dfrobot-ai10
    ref: main
    files:
      - packages/core.yaml         # Decision, feedback, interface to Home Assistant
      - packages/ai10.yaml         # Face and palm (SEN0677)
      - packages/fingerprint.yaml  # Fingerprint (R503 / Grow), optional
```

You need at least one of `ai10.yaml` and `fingerprint.yaml`. Every entity name is a substitution (`name_authorized`, `name_ai_start`, …), so you can translate them or keep the names of an existing device.

`binary_sensor.…_authorized` is on for the time set in *Authorization Time* after somebody was let in. The scripts `access_show_granted`, `access_show_denied` and `access_show_idle` are hooks for your own lights and sounds:

```yaml
script:
  - id: !extend access_show_granted
    then:
      - output.turn_on: buzzer
```

## 2. Integration and card

1. In the Marketplace (HACS before Home Assistant 2026.11), add `https://github.com/BobMcGlobus/esphome-dfrobot-ai10` as a custom repository of the type *Integration* and install **Access Panel**. Without it, copy `custom_components/access_panel` to your configuration directory.
2. Restart Home Assistant, then add the integration **Access Panel** and choose the panel.
3. Add the card **Access Panel** to a dashboard. It comes with the integration, there is no resource to add.

Faces and palms that are already enrolled become people with their name and keep access. **Fingers have no name on the sensor, so they are denied until you assign them** in the card, below *Not assigned*.

The integration adds an event entity (`granted`, `denied`, `rejected` with person, method and reason) and a sensor with the last person, for example to greet somebody or to be notified about strangers:

```yaml
triggers:
  - trigger: state
    entity_id: event.terrace_access
    not_from: unavailable
conditions:
  - condition: state
    entity_id: event.terrace_access
    attribute: event_type
    state: rejected
actions:
  - action: notify.notify
    data:
      message: Somebody unknown is at the terrace door.
```

## Who decides?

Without the integration the panel lets in everybody who is enrolled. With it, Home Assistant decides within a fraction of a second, and the panel remembers that it has to ask: if Home Assistant is down, nobody is let in (`no_response`). Removing or disabling the integration hands the decision back to the panel. If the panel was offline at that moment, call its action `access_set_managed` with `managed: false` later.

A face sensor is a convenience, not a high-security lock. Have a key.

# Sensor component

## Features

- **Face recognition** — enroll and recognize faces with UID + username
- **Palm vein recognition** — enroll and recognize palm veins (same API, sensor auto-detects)
- **QR code scanning** — read QR codes with configurable timeout
- **User management** — enroll with progress, delete, list users with their names
- **Continuous recognition** — keeps scanning for as long as you ask, also when the sensor gives up on its own
- **Command queue** — commands never abort each other; starting a scan during an enrollment waits for its end
- **ESPHome automations** — native triggers for everything that happens
- **Non-blocking** — async state machine, no `delay()` calls in the main loop
- **Pure ESPHome** — no Arduino library dependency, works with ESP-IDF framework

## Hardware

| Pin | Connection |
|-----|-----------|
| SEN0677 VCC | **5V** (not 3.3V!) |
| SEN0677 GND | GND |
| SEN0677 TX | ESP32 RX pin |
| SEN0677 RX | ESP32 TX pin |

> **Important:** The sensor requires 5V power. UART logic levels are 3.3V compatible — no level shifter needed for data lines.

> **ESP32-S3 PSRAM note:** If your board has PSRAM (ESP32-S3R8), GPIO33–37 may conflict with the PSRAM interface. Either avoid these pins, or disable PSRAM in your config:
> ```yaml
> esp32:
>   framework:
>     type: esp-idf
>     sdkconfig_options:
>       CONFIG_SPIRAM: "n"
> ```

## Installation

```yaml
external_components:
  - source: github://BobMcGlobus/esphome-dfrobot-ai10@main
    components: [dfrobot_ai10]
```

For development, clone the repository and use `source: { type: local, path: components }`.

## Configuration

### Minimal setup

```yaml
uart:
  id: uart_ai10
  tx_pin: GPIO33
  rx_pin: GPIO34
  baud_rate: 115200

dfrobot_ai10:
  id: ai10_sensor
  uart_id: uart_ai10
```

### Automation triggers (recommended)

The component provides native ESPHome triggers for recognition events — no polling required.

#### `on_recognized` — face or palm vein match

Fires when the sensor successfully identifies a registered user. Provides two variables:

- `name` (`std::string`) — the enrolled username
- `uid` (`uint16_t`) — the user ID (≤1000 = face, >1000 = palm)

```yaml
dfrobot_ai10:
  id: ai10_sensor
  uart_id: uart_ai10

  on_recognized:
    then:
      - logger.log:
          format: "Recognized: %s (UID %d)"
          args: [ 'name.c_str()', 'uid' ]
      - homeassistant.event:
          event: esphome.ai_recognized
          data:
            name: !lambda 'return name;'
            uid: !lambda 'return to_string(uid);'
```

#### `on_qr_scanned` — QR code read

Fires when a QR code is successfully decoded. Provides one variable:

- `qr_data` (`std::string`) — the decoded QR code content

```yaml
dfrobot_ai10:
  id: ai10_sensor
  uart_id: uart_ai10

  on_qr_scanned:
    then:
      - logger.log:
          format: "QR Code: %s"
          args: [ 'qr_data.c_str()' ]
      - text_sensor.template.publish:
          id: last_qr_code
          state: !lambda 'return qr_data;'
```

### Buttons (appear in Home Assistant)

```yaml
button:
  - platform: template
    name: "Start Recognition"
    on_press:
      - lambda: id(ai10_sensor)->start_recognition(30, true);

  - platform: template
    name: "Stop Recognition"
    on_press:
      - lambda: id(ai10_sensor)->stop_recognition();

  - platform: template
    name: "Scan QR Code"
    on_press:
      - lambda: id(ai10_sensor)->scan_qr_code(15);
```

### Actions (for calls with parameters)

```yaml
api:
  actions:
    - action: enroll_user
      variables:
        user_name: string
        is_admin: bool
      then:
        - lambda: |-
            uint8_t admin = is_admin ? 1 : 0;
            id(ai10_sensor)->enroll_user(admin, user_name.c_str(), 10);

    - action: delete_user
      variables:
        uid: int
      then:
        - lambda: id(ai10_sensor)->delete_user(uid);

    - action: start_recognition
      variables:
        timeout: int
        continuous: bool
      then:
        - lambda: id(ai10_sensor)->start_recognition(timeout, continuous);
```

### Template sensors (optional, for HA dashboards)

The `on_recognized` trigger is the recommended way to react to events. If you additionally want persistent state in Home Assistant (e.g. for dashboard cards), you can use template sensors — see [example.yaml](example.yaml) for a complete working configuration.

## API Reference

All methods can be called from ESPHome lambdas via `id(ai10_sensor)->method()`.

Commands wait in a queue, so none of them blocks the main loop or interrupts another one.

| Method | Description |
|--------|-------------|
| `start_recognition(timeout, continuous)` | Scan for faces and palms. With `continuous=true` the scan goes on after a match until the timeout is over. |
| `start_session(max_seconds)` | Same as `start_recognition(max_seconds, true)`. |
| `stop_recognition()` | Stop scanning. Does not touch a running enrollment. |
| `enroll_user(admin, name, timeout)` | Enroll a new face or palm. `admin`: 0=normal, 1=admin. |
| `cancel_enroll()` | Cancel an enrollment. |
| `delete_user(uid)` | Delete a specific user by UID. |
| `delete_all_users()` | Delete all enrolled users. |
| `refresh_users()` | Read all users including their names. Happens after every start on its own. |
| `scan_qr_code(timeout)` | Start QR code scanning with timeout in seconds. |
| `send_reset()` | Drop all commands and return the sensor to idle. |

### Getters (for use in template sensors)

| Getter | Returns | Description |
|--------|---------|-------------|
| `is_online()` | `bool` | The sensor answers |
| `is_scanning()` / `is_enrolling()` | `bool` | What the sensor is busy with |
| `is_face_detected()` | `bool` | `true` while a face/palm is in front of sensor |
| `is_recognized()` | `bool` | `true` after a successful recognition |
| `get_last_uid()` | `uint16_t` | UID of last recognized user |
| `get_last_user_name()` | `std::string` | Name of last recognized user |
| `get_last_type()` | `RecognitionType` | `TYPE_FACE`, `TYPE_PALM`, or `TYPE_QR` |
| `get_last_qr_data()` | `std::string` | Content of last scanned QR code |
| `get_users()` | `std::vector<User>` | Enrolled users with `uid`, `name` and `admin` |
| `get_user_count()` | `size_t` | Number of enrolled users |

### Triggers

| Trigger | Variables | Description |
|---------|-----------|-------------|
| `on_recognized` | `name` (string), `uid` (uint16) | Face/palm recognized |
| `on_rejected` | `reason` (string) | Somebody is there, but unknown (`unknown_user`) or not alive (`liveness_failed`) |
| `on_qr_scanned` | `qr_data` (string) | QR code read |
| `on_enroll_progress` | `hint` (string) | Position while enrolling: `hold`, `not_visible`, `too_far`, `too_close`, `too_left`, … |
| `on_enrolled` | `name` (string), `uid` (uint16) | Enrollment finished |
| `on_enroll_failed` | `reason` (string) | `timeout`, `already_enrolled`, `max_users`, `cancelled`, … |
| `on_users_updated` | — | The user list changed or was read |

The position hints follow the documentation of a related sensor family; DFRobot does not document them for the SEN0677.

## How It Works

### Face vs. Palm Vein

The sensor automatically detects whether it sees a face or a palm — there is no separate command. The same `enroll_user()` and `start_recognition()` calls work for both. The difference is indicated by the **UID range** returned:

- **UID ≤ 1000** → Face
- **UID > 1000** → Palm vein

### User Names

The sensor uses the **username as a unique key**. You cannot enroll the same name twice — even for different biometric types. To enroll both face and palm for the same person, use slightly different names (e.g., `"Jonas"` for face, `"Jonas-Palm"` for palm vein).

### Command Flow

1. A command is queued. A running scan is stopped for it and resumed afterwards.
2. A RESET is sent; once the sensor confirms it, the actual command follows.
3. The reply is processed and triggers are fired. A sensor that does not answer is reported as offline.

RESET does **not** end a continuous recognition. The component replaces it with a one second single recognition that ends by itself.

### Protocol

The sensor communicates at 115200 baud using a binary protocol:

```
TX: [0xEF][0xAA][CMD][LenH][LenL][payload...][XOR]
RX: [0xEF][0xAA][MsgID][LenH][LenL][payload...][XOR]
```

- **Sync word:** `0xEF 0xAA`
- **Checksum:** XOR of all bytes between sync and checksum
- **MsgID 0x00 (Reply):** Response to a command — contains `cmd_echo + result + data`
- **MsgID 0x01 (Note):** Asynchronous notification — face position, bounding box, state

## Tested Hardware

- **Sensor:** DFRobot SEN0677 AI Binocular Vision Sensor
- **MCU:** ESP32-S3 (Waveshare ESP32-S3-ETH, W5500 Ethernet)
- **Framework:** ESP-IDF (ESPHome 2026.12)
- **Baud rate:** 115200 (fixed, cannot be changed)

## Development

```bash
# Firmware as a Linux program against simulated sensors
pip install -r tests/firmware/requirements.txt && (cd tests/firmware && pytest)

# Integration
pip install -r tests/integration/requirements.txt && (cd tests/integration && pytest)
```

## License

MIT License — protocol details derived from the [DFRobot_AI10](https://github.com/DFRobot/DFRobot_AI10) library (also MIT).

## Credits

- Protocol reverse-engineered from [DFRobot_AI10 Arduino library](https://github.com/DFRobot/DFRobot_AI10) source code
- Built for ESPHome using the [external components](https://esphome.io/components/external_components.html) framework