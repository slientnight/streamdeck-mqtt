# Streamdeck MQTT

> **Fork note:** This is a fork of [LukasOchmann/streamdeck-mqtt](https://github.com/LukasOchmann/streamdeck-mqtt) with native (Docker-free) installation support for Raspberry Pi Zero W (ARMv6) and a pre-configured Home Assistant office control layout. See [Installation (Native, Pi Zero W)](#installation-native-pi-zero-w) for the non-Docker setup guide.

A Stream Deck to Home Assistant bridge via MQTT. It is using this [library](https://github.com/abcminiuser/python-elgato-streamdeck#python-elgato-stream-deck-library).

## What this fork changes

| Area | Original | This fork |
|------|----------|-----------|
| Installation | Docker only | Docker + native install on Pi Zero W (ARMv6) |
| `main.py` | Queries deck before `deck.open()` | Calls `deck.open()` immediately after enumeration |
| `StreamDeckMQTT.py` | Calls `self.deck.open()` again inside `init()` | Removed duplicate open (deck is already open) |
| HIDAPI backend | Assumes libusb | Supports hidraw backend (required on Pi Zero W) |
| Key layout | Empty by default | Pre-configured 15-key office control layout (lights, fan, outlet, Nanoleaf, Pi status folder) |
| HA automations | None included | 13 MQTT-triggered automations for office devices, plus one that updates key 0's icon |
| 3D-printed stand | None | One-piece PLA stand for the Stream Deck and the Pi in an Argon POD case. See [3D-printed stand](#3d-printed-stand) |

## 3D-printed stand

The [`case/`](case/README.md) folder has a one-piece PLA stand that holds the Stream Deck Original at a 45 degree face angle, with the Pi in an [Argon POD case](https://argon40.com/products/pod-case-with-hdmi-usb-module) slid into the base underneath. It has a cable bay at the back with zip-tie anchors for the extra USB cable, pockets for the deck's rubber feet, recesses for stick-on bumpers, and it prints with no supports.

| Front | Back: cable bay and POD |
|---|---|
| ![Printed v6 stand in yellow PLA holding the Stream Deck, front view](case/stand_photo_front.jpg) | ![Printed v6 stand from behind, with the coiled USB cable in the bay and the Argon POD ports below](case/stand_photo_back.jpg) |

![Stand side cuts with the deck in place](case/deck_pod_stand_side.png)

Download [`case/deck_pod_stand.stl`](case/deck_pod_stand.stl) and load it as it is, since it is already saved in its print orientation. Print settings, a fit-test part, the parametric generator and the change history are in [case/README.md](case/README.md).

## My Key Layout (Elgato Stream Deck Original, 15 keys)

![Stream Deck layout](docs/streamdeck-layout.jpg)

14 of the 15 keys are in use, and key 2 is free. The office light and Key Light brightness keys are single cycle keys (each press steps to the next level), which freed keys 2 and 5. Key 5 now opens the Pi status folder.

```
+--------------+--------------+--------------+--------------+--------------+
| 0: Office    | 1: Office    | 2: (blank)   | 3: Key Light | 4: Key Light |
| Light toggle | Bright cycle |              | toggle       | Bright cycle |
+--------------+--------------+--------------+--------------+--------------+
| 5: Pi folder | 6: Key Light | 7: Fan       | 8: Fan       | 9: Fan       |
| (status)     | color temp   | HIGH         | MEDIUM       | LOW          |
+--------------+--------------+--------------+--------------+--------------+
| 10: Fan      | 11: Outlet   | 12: Nanoleaf | 13: Nanoleaf | 14: Nanoleaf |
| OFF          | toggle       | toggle       | Bright cycle | pattern cycle|
+--------------+--------------+--------------+--------------+--------------+
```

### Key Actions

| Key | Icon | Action |
|-----|------|--------|
| 0 | `mdi:lightbulb`, yellow when on, gray when off | Toggle the office ceiling light (Inovelli dimmer). An automation updates the icon color when the light changes |
| 1 | `mdi:brightness-6` (white) | Office light brightness cycle: 25% → 50% → 75% → 100% → 25%. Turns on at 25% if off |
| 2 | (blank) | Free |
| 3 | `mdi:lightbulb-spot` (orange) | Toggle the Elgato Key Light |
| 4 | `mdi:brightness-6` (orange) | Key Light brightness cycle: 25% → 50% → 75% → 100% → 25%. Turns on at 25% if off |
| 5 | `mdi:raspberry-pi` (green) | Opens the Pi status folder (see [Pi status folder and reliability](#pi-status-folder-and-reliability)) |
| 6 | `mdi:thermometer` (purple) | Cycle Key Light color temp (3000K → 4500K → 6500K) |
| 7 | `mdi:fan-speed-3` | Office fan HIGH (99%) |
| 8 | `mdi:fan-speed-2` | Office fan MEDIUM (66%) |
| 9 | `mdi:fan-speed-1` | Office fan LOW (33%) |
| 10 | `mdi:fan-off` (red) | Office fan OFF |
| 11 | `mdi:power-plug` (green) | Toggle the office outlet |
| 12 | Nanoleaf icon (green) | Toggle the office Nanoleaf panels |
| 13 | Brightness icon (yellow) | Nanoleaf brightness cycle: 25% → 50% → 75% → 100% → 25% |
| 14 | Palette icon (purple) | Nanoleaf pattern cycle: solid → linear → radial → rainbow |

Keys 1, 2, 4 and 5 are set over MQTT with retained `streamdeck/config/<key>` messages, for example:

```sh
mosquitto_pub -r -t streamdeck/config/1 -m '{"type": "icon", "icon": "mdi:brightness-6", "color": "white"}'
mosquitto_pub -r -t streamdeck/config/2 -m '{}'
mosquitto_pub -r -t streamdeck/config/5 -m '{"type": "folder", "page": "pi", "icon": "mdi:raspberry-pi", "color": "green"}'
```

### Home Assistant Automations

These automations listen for the Stream Deck's MQTT messages and control the matching entities:

| Automation | MQTT Topic | HA Entity |
|------------|-----------|-----------|
| StreamDeck - Office Light Toggle | `streamdeck/0` | `light.office_office_celling_light` |
| Stream Deck - Update Key 0 on Light Change | publishes `streamdeck/config/0` | Sets key 0's icon color from `light.office_office_celling_light` |
| StreamDeck - Office Light Brightness Cycle | `streamdeck/1` | `light.office_office_celling_light` |
| StreamDeck - Key Light Toggle | `streamdeck/3` | `light.elgato_bw36j1a00874` |
| StreamDeck - Key Light Brightness Cycle | `streamdeck/4` | `light.elgato_bw36j1a00874` |
| StreamDeck - Key Light Color Temp Cycle | `streamdeck/6` | `light.elgato_bw36j1a00874` + `input_select.key_light_color_temp` |
| StreamDeck - Office Fan High | `streamdeck/7` | `fan.office_office_fan` |
| StreamDeck - Office Fan Medium | `streamdeck/8` | `fan.office_office_fan` |
| StreamDeck - Office Fan Low | `streamdeck/9` | `fan.office_office_fan` |
| StreamDeck - Office Fan Off | `streamdeck/10` | `fan.office_office_fan` |
| StreamDeck - Office Outlet Toggle | `streamdeck/11` | `switch.office_office_outlet` |
| StreamDeck - Nanoleaf Toggle | `streamdeck/12` | `light.office_nanoleaf_panels` |
| StreamDeck - Nanoleaf Brightness Cycle | `streamdeck/13` | `number.office_nanoleaf_brightness` |
| StreamDeck - Nanoleaf Pattern Cycle | `streamdeck/14` | `select.office_nanoleaf_pattern` |

Key 5 (Pi folder) has no automation: folder navigation happens on the Pi and is not published.

The older "Brightness Down" automations for `streamdeck/2` and `streamdeck/5` are kept but disabled, since those keys are no longer brightness keys.

### HA Helpers Required

| Helper | Type | Purpose |
|--------|------|---------|
| `input_select.key_light_color_temp` | Input Select (3000, 4500, 6500) | Tracks color temp cycle state for Key Light |

The Nanoleaf keys use the entities of the Nanoleaf integration in HA (`light.office_nanoleaf_panels`, `number.office_nanoleaf_brightness`, `select.office_nanoleaf_pattern`).

### Notes

- The Inovelli dimmer must be in **Dimmer mode** (not On/Off mode) for brightness controls to work. Check `select.office_office_celling_light_dimmer_mode` in HA.
- The brightness cycles pick the next step from the light's current brightness, so they also work after the brightness was changed somewhere else.
- The color temp cycle button rotates through warm (3000K) → neutral (4500K) → cool (6500K) on each press.
- The office fan uses percentage-based speed: 33% (low), 66% (medium), 99% (high).
- Home Assistant also gets the Pi's own health (connection, Wi-Fi, CPU temperature, uptime, power) as sensors. See [Home Assistant sensors](#home-assistant-sensors).


## Hardware

| Part | Notes |
| --- | --- |
| Elgato Stream Deck | Original, Original V2, MK.2, Mini, Mini MK.2, XL, XL V2, Neo, Plus and Pedal are supported by the underlying [python-elgato-streamdeck](https://github.com/abcminiuser/python-elgato-streamdeck) library |
| Raspberry Pi Zero W | Original Pi Zero / Zero W (ARMv6). This fork exists because the original Docker images don't support ARMv6 |
| microSD card | 8 GB or more, for Raspberry Pi OS Lite |
| Power supply | The official supply for your Pi model |
| USB OTG adapter | micro-USB (male) to USB-A (female), plugged into the **middle** port labelled `USB`, not the one labelled `PWR` |
| Powered USB hub | Recommended. The Stream Deck draws more current than the Pi Zero can reliably provide — if the deck resets or is not detected, a powered hub fixes it |
| 3D-printed stand (optional) | A one-piece PLA stand that holds the Stream Deck Original at 45 degrees with the Pi in an Argon POD case underneath and a cable bay at the back. Prints without supports. See [case/](case/README.md) |

> **Want Docker instead?** If you're running a Pi 3/4/5 or Pi Zero 2 W, the original repo has pre-built Docker images that work out of the box. See [LukasOchmann/streamdeck-mqtt](https://github.com/LukasOchmann/streamdeck-mqtt) for the Docker setup.

## Installation (Native, Pi Zero W)

### 1. Flash the OS

Use the [Raspberry Pi Imager](https://www.raspberrypi.com/software/) and pick
**Raspberry Pi OS Lite (32-bit)**. In the settings dialog configure:

- hostname (e.g. `streamdeck`)
- username and password
- Wi-Fi SSID and password — the Pi Zero W only supports **2.4 GHz** networks
- enable SSH

Write the card, plug in the Stream Deck via the OTG adapter (or powered hub), and power up.

### 2. Install system dependencies

```sh
sudo apt update
sudo apt install -y git python3 python3-venv python3-dev build-essential pkg-config \
  libcairo2-dev libhidapi-hidraw0 libhidapi-libusb0 libhidapi-dev \
  libusb-1.0-0-dev libffi-dev libjpeg-dev zlib1g-dev \
  libfreetype6-dev liblcms2-dev libopenjp2-7-dev libtiff-dev fonts-dejavu-core
```

### 3. Fix HIDAPI backend

The Pi Zero W needs the hidraw backend symlinked in place of libusb:

```sh
sudo ln -sf libhidapi-hidraw.so.0.0.0 /usr/lib/arm-linux-gnueabihf/libhidapi-libusb.so.0
sudo ln -sf libhidapi-hidraw.so.0.0.0 /usr/lib/arm-linux-gnueabihf/libhidapi-libusb.so
sudo ldconfig
```

### 4. Udev rules

Create `/etc/udev/rules.d/99-streamdeck.rules`:

```
SUBSYSTEM=="usb", ATTRS{idVendor}=="0fd9", MODE="0666"
KERNEL=="hidraw*", ATTRS{idVendor}=="0fd9", MODE="0666"
```

Then reload:

```sh
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Unplug and replug the Stream Deck after this step.

### 5. Clone and install

```sh
cd ~
git clone https://github.com/slientnight/streamdeck-mqtt.git
cd streamdeck-mqtt
python3 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip setuptools wheel
./.venv/bin/python -m pip install --prefer-binary -r requirements.txt
```

### 6. Configure

Create `.env`:

```
MQTT_HOST=192.168.1.50
MQTT_PORT=1883
MQTT_USER=your-mqtt-user
MQTT_PASS=your-mqtt-password
```

Create `data.json`:

```json
{"brightness":60,"keys":[]}
```

### 7. Test

```sh
./.venv/bin/python src/main.py
```

The log prints the deck type, key count, and serial number — you need the serial number to address the deck individually via MQTT.

### 8. Systemd service (auto-start on boot)

Create `/etc/systemd/system/streamdeck-mqtt.service`:

```ini
[Unit]
Description=Stream Deck MQTT bridge
Wants=network-online.target
After=network-online.target

[Service]
Type=notify
NotifyAccess=main
User=<your-user>
WorkingDirectory=/home/<your-user>/streamdeck-mqtt
ExecStart=/home/<your-user>/streamdeck-mqtt/.venv/bin/python src/main.py
Environment=PYTHONUNBUFFERED=1
Restart=always
RestartSec=10
WatchdogSec=60

[Install]
WantedBy=multi-user.target
```

`Restart=always` restarts the bridge if the Stream Deck drops off USB (the bridge exits on purpose), and `WatchdogSec` restarts it if it hangs.

Then enable:

```sh
sudo systemctl daemon-reload
sudo systemctl enable --now streamdeck-mqtt
```


## Pi status folder and reliability

The last key of the main page opens a **Pi** folder when that slot is empty in `data.json` (your saved keys are never changed). Set `STREAMDECK_PI_FOLDER=0` to turn it off, or `STREAMDECK_PI_FOLDER_KEY=<index>` to use another key.

If every key is in use, put the folder on any key instead, either in `data.json` or over MQTT:

```sh
mosquitto_pub -t streamdeck/config/5 -m '{"type": "folder", "page": "pi", "icon": "mdi:raspberry-pi", "color": "green"}'
```

| Folder key | Shows |
| --- | --- |
| 0 | Back to the main page |
| 1 | Link: whether the Pi is connected to the MQTT broker, and how many drops since start |
| 2 | CPU temperature |
| 3 | Wi-Fi signal (dBm) |
| 4 | Uptime |
| 5 | Power: undervoltage or throttling (`vcgencmd get_throttled`) |
| last | Reboot. Hold for 2 seconds, then release |

Values are read on the Pi itself, so the folder works without extra software. Navigation presses are not published, so existing automations are unaffected.

### Reboot key

The reboot key reboots the Pi directly with `sudo -n /usr/bin/systemctl reboot`. No other software is needed, but the service user needs permission for that one command. Create the rule with `visudo` so a typo cannot lock you out of `sudo`:

```sh
sudo visudo -f /etc/sudoers.d/streamdeck-reboot
```

Add this single line, replacing `slientnight` with the user in your systemd unit:

```
slientnight ALL=(root) NOPASSWD: /usr/bin/systemctl reboot
```

The rule allows only that exact command. Without it the key shows **NO SUDO** and nothing happens.

### Home Assistant sensors

The bridge publishes these by MQTT discovery under a **Stream Deck (hostname)** device. They are marked unavailable when the Pi goes offline.

| Entity | Source |
| --- | --- |
| Stream Deck Pi (connectivity) | `streamdeck/status`, `online` or `offline`, with a last will |
| Wi-Fi signal (dBm) | `/proc/net/wireless` |
| CPU temperature | `/sys/class/thermal` |
| Uptime | `/proc/uptime` |
| Load (1 min) | `/proc/loadavg` |
| Power | `vcgencmd get_throttled` (OK, UNDERVOLT, THROTTLED, ...) |

Values go to `streamdeck/<hostname>/telemetry` as JSON every 60 seconds. `PI_MONITOR_HOST` in `.env` overrides the hostname used in topics and entity IDs.

### What changed for reliability

- Subscriptions are redone on every reconnect (they used to be lost after a dropped connection).
- The bridge connects in the background with retry back-off, so a broker that is down at boot no longer stops the service.
- The service exits when the Stream Deck disappears from USB so systemd restarts it, and a systemd watchdog restarts a hung process.
- If the Pi drops off Wi-Fi often, turn off Wi-Fi power saving with `sudo iw dev wlan0 set power_save off`. To keep it after a reboot, use a systemd unit or a NetworkManager setting. Check the current state with `iw dev wlan0 get power_save`.

### Tests

```sh
python3 -m unittest discover -s tests
```


## Data.json

| key | type |  | description |
| --- | --- | --- | --- |
| brightness | number[0 - 100] | required | The brightness that should be displayed |
| keys | array | required | Configuration per key |


### keys

| key | type | | description |
| ---| --- |  --- | --- |
| type | enum("icon") | required | currently unused, but required to be "icon" |
| icon | string | required | a mdi string from home assistant like mdi:lightbulb or actual svg content |
| color | hex color or color name | optional | that color will be set to fill the mdi icon or svg. Defaults to "blue" |

## MQTT settings

To Configure the MQTT-Client there are Environment Variables.

|name||Description|
| --- | --- | --- |
| MQTT_HOST | required | the host address of what MQTT Broker you will use |
| MQTT_PORT| optional; default 1883 | If you do different port then 1883 u can use this to change it |
| MQTT_USER | required | The user-name that is registered at the broker |
| MQTT_PASS | optional (i guess) | You can omit the password if you have an unsecured broker |

## Topics

### Subscribe

The service subscribes the main topic `streamdeck/` and `streamdeck/<serialNumber>/`.
If you want to run multiple instances you should send the versions with <serialNumber>.

#### `streamdeck/brightness` & `streamdeck/<serialNumber>/brightness`

It updates the brightness. Valid are values between 0 and 100 where 0 means off and 100 means full brightness.
Payload type Int.

The value will be persisted in the `data.json`.

#### `streamdeck/sleep` & `streamdeck/<serialNumber>/sleep`

Just a shortcut to set the brightness to 0.

#### `streamdeck/wake` & `streamdeck/<serialNumber>/wake`

Sets the brightness to the last set brightness from the `data.json`.

#### `streamdeck/config` & `streamdeck/<serialNumber>/config`

Will override all keys. The payload has the same Schema as the Keys in the `data.json`.

#### `streamdeck/config/<keyIdx>` & `streamdeck/<serialNumber>/config/<keyIdx>`

It updates the one key by the index. Please see the key-schema.

### Publish

Every key-press will publish the following Topics

Use
`streamdeck/<key>` or 
`streamdeck/<key>/<serialNumber>`
for regular button push events.

If you want to use keys as a e.g. dimmer you can listen to
`streamdeck/<key>/down`
`streamdeck/<key>/<serialNumber>/down`
and
`streamdeck/<key>/up`
`streamdeck/<key>/<serialNumber>/up`


