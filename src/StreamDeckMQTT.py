from StreamDeck.DeviceManager import DeviceManager
import paho.mqtt.client as mqtt
from cairosvg import svg2png
import threading
import signal
import json
import sys
import os
import time
from types import SimpleNamespace
from jsonschema import validate
from StreamDeck.ImageHelpers import PILHelper
from PIL import Image, ImageDraw, ImageFont
import io
import requests
import xml.etree.ElementTree

import pages
import pi_status


# Configuration constants
DEFAULT_BRIGHTNESS = 60
DEFAULT_ICON_COLOR = "blue"
ICON_DOWNLOAD_TIMEOUT = 5
CONFIG_FILE = "data.json"
STATUS_TOPIC = "streamdeck/status"
STATUS_REFRESH_SECONDS = 5
TELEMETRY_SECONDS = 60

# Pi health sensors published to Home Assistant by MQTT discovery:
# (key in pi_status.snapshot(), name, unit, device_class, icon)
TELEMETRY_SENSORS = (
    ("wifi_dbm", "Wi-Fi signal", "dBm", "signal_strength", None),
    ("cpu_temp", "CPU temperature", "°C", "temperature", None),
    ("uptime_s", "Uptime", "s", "duration", None),
    ("load_1m", "Load (1 min)", None, None, "mdi:speedometer"),
    ("power", "Power", None, None, "mdi:flash"),
)

SEVERITY_COLORS = {
    "ok": (60, 210, 110),
    "warn": (255, 190, 40),
    "bad": (255, 70, 70),
    "na": (140, 140, 140),
}
LABEL_COLOR = (170, 170, 170)

keySchema = {
    "type": "object",
    "properties": {
        "type": {
            "type": "string",

        },
        "icon": {"type": "string"},
    },
    "required": ["icon", "type"]
}

keyCollectionSchema = {
    "type": "array",
    "items": keySchema
}


iconDownloadPath = "https://raw.githubusercontent.com/Templarian/MaterialDesign-SVG/refs/heads/master/svg/{}.svg"

FONT_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
)


def load_font(size):
    for path in FONT_PATHS:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)
    except TypeError:
        return ImageFont.load_default()


def fit_font(draw, text, max_width, start_size, min_size=10):
    size = start_size
    while size > min_size:
        font = load_font(size)
        if draw.textlength(text, font=font) <= max_width:
            return font
        size -= 2
    return load_font(min_size)


class StreamDeckMQTT:
    def __init__(self, mqttClient, deck):
        self.running = True
        self.mqtt_client = mqttClient
        self.deck = deck
        self.config_lock = threading.Lock()

        # Connection state, shown on the Pi page and published for Home Assistant
        self.mqtt_connected = False
        self.disconnects = 0

        # Pages (folders). None is the main page.
        self.page = None
        self.host = pages.monitor_host(os.environ)
        self.pi_folder_enabled = os.environ.get("STREAMDECK_PI_FOLDER", "1") != "0"
        self.hold = pages.HoldTracker(on_ready=self._hold_ready)
        self._status_cache = {}

        try:
            with open(CONFIG_FILE) as f:
                self.config = json.load(f)
        except FileNotFoundError:
            print(f"Warning: {CONFIG_FILE} not found, using default configuration")
            self.config = {
                "brightness": DEFAULT_BRIGHTNESS,
                "keys": []
            }
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON in {CONFIG_FILE}: {e}")
            self.config = {
                "brightness": DEFAULT_BRIGHTNESS,
                "keys": []
            }
        except Exception as e:
            print(f"Error loading configuration: {e}")
            self.config = {
                "brightness": DEFAULT_BRIGHTNESS,
                "keys": []
            }

        # Initialize missing keys (fixed off-by-one error: i >= instead of i >)
        for i in range(self.deck.key_count()):
            if i >= len(self.config["keys"]):
                print(f"Initializing key {i}")
                self.config["keys"].append({})

        # Built-in pages, extended by "pages" in data.json
        self.pages = {"pi": pages.default_pi_page(self.deck.key_count(), self.host)}
        for name, keys in (self.config.get("pages") or {}).items():
            if isinstance(keys, list):
                self.pages[name] = (keys + [{}] * self.deck.key_count())[:self.deck.key_count()]

        print("continue")
        # Stream Deck Setup
        self.init()

        # Signal Handler
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)

        self._status_thread = threading.Thread(target=self._status_loop, daemon=True)
        self._status_thread.start()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def signal_handler(self, signum, frame):
        print("\nShutting down...")
        self.running = False
        self.stop()
        sys.exit(0)

    def deck_alive(self):
        """False once the Stream Deck has been unplugged or has dropped off USB."""
        try:
            return bool(self.deck.connected())
        except Exception:
            try:
                return bool(self.deck.is_open())
            except Exception:
                return False

    def stop(self):
        self.running = False
        try:
            if hasattr(self, 'mqtt_client'):
                self.mqtt_client.publish(STATUS_TOPIC, "offline", qos=1, retain=True)
        except Exception:
            pass
        try:
            if hasattr(self, 'deck') and self.deck:
                self.deck.reset()
                self.deck.close()
        except Exception as e:
            print(f"Warning: could not close deck cleanly: {e}")
        if hasattr(self, 'mqtt_client'):
            self.mqtt_client.loop_stop()
            self.mqtt_client.disconnect()

    def _save_config(self):
        """Thread-safe config save"""
        with self.config_lock:
            with open(CONFIG_FILE, 'w') as f:
                json.dump(self.config, f, indent=2)

    # ------------------------------------------------------------------
    # MQTT connection handling
    # ------------------------------------------------------------------

    def attach(self):
        """Register the MQTT callbacks. Call before connecting."""
        self.mqtt_client.on_connect = self.on_connect
        self.mqtt_client.on_disconnect = self.on_disconnect
        self.mqtt_client.on_message = self.on_message

    def subscribe_all(self):
        serialNumber = self.deck.get_serial_number()
        self.mqtt_client.subscribe("streamdeck/")
        self.mqtt_client.subscribe("streamdeck/{}".format(serialNumber))

        self.mqtt_client.subscribe("streamdeck/brightness")
        self.mqtt_client.subscribe("streamdeck/{}/brightness".format(serialNumber))

        self.mqtt_client.subscribe("streamdeck/sleep")
        self.mqtt_client.subscribe("streamdeck/{}/sleep".format(serialNumber))

        self.mqtt_client.subscribe("streamdeck/wake")
        self.mqtt_client.subscribe("streamdeck/{}/wake".format(serialNumber))

        self.mqtt_client.subscribe("streamdeck/config")
        self.mqtt_client.subscribe("streamdeck/{}/config".format(serialNumber))

        for idx in range(0, self.deck.key_count()):
            self.mqtt_client.subscribe("streamdeck/config/{}".format(idx))
            self.mqtt_client.subscribe("streamdeck/{}/config/{}".format(serialNumber, idx))

    def _device(self):
        return {
            "identifiers": ["streamdeck_{}".format(self.host)],
            "name": "Stream Deck ({})".format(self.host),
        }

    def telemetry_topic(self):
        return "streamdeck/{}/telemetry".format(self.host)

    def publish_discovery(self):
        """Home Assistant MQTT discovery: a 'Pi connected' sensor plus Pi health sensors."""
        payload = {
            "name": "Stream Deck Pi",
            "unique_id": "streamdeck_{}_link".format(self.host),
            "state_topic": STATUS_TOPIC,
            "payload_on": "online",
            "payload_off": "offline",
            "device_class": "connectivity",
            "device": self._device(),
        }
        self.mqtt_client.publish(
            "homeassistant/binary_sensor/streamdeck_{}/config".format(self.host),
            json.dumps(payload), qos=1, retain=True)

        for key, name, unit, device_class, icon in TELEMETRY_SENSORS:
            sensor = {
                "name": name,
                "unique_id": "streamdeck_{}_{}".format(self.host, key),
                "state_topic": self.telemetry_topic(),
                "value_template": "{{ value_json.%s }}" % key,
                "availability_topic": STATUS_TOPIC,
                "payload_available": "online",
                "payload_not_available": "offline",
                "device": self._device(),
            }
            if unit:
                sensor["unit_of_measurement"] = unit
                sensor["state_class"] = "measurement"
            if device_class:
                sensor["device_class"] = device_class
            if icon:
                sensor["icon"] = icon
            if key in ("wifi_dbm", "cpu_temp", "uptime_s", "load_1m"):
                sensor["entity_category"] = "diagnostic"
            self.mqtt_client.publish(
                "homeassistant/sensor/streamdeck_{}_{}/config".format(self.host, key),
                json.dumps(sensor), qos=1, retain=True)

    def publish_telemetry(self):
        """Send the current Pi health values. Safe to call from any thread."""
        if not self.mqtt_connected:
            return
        try:
            self.mqtt_client.publish(self.telemetry_topic(),
                                     json.dumps(pi_status.snapshot()), qos=0, retain=True)
        except Exception as e:
            print(f"Warning: telemetry publish failed: {e}")

    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        # Runs on the first connect and after every reconnect. Subscriptions
        # are not kept across a dropped connection, so they are redone here.
        if getattr(reason_code, "is_failure", False):
            print(f"MQTT connect refused: {reason_code}")
            return
        print("MQTT connected")
        self.mqtt_connected = True
        try:
            self.subscribe_all()
            client.publish(STATUS_TOPIC, "online", qos=1, retain=True)
            self.publish_discovery()
        except Exception as e:
            print(f"Error after MQTT connect: {e}")
        self.publish_telemetry()
        self._refresh_status()

    def on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties=None):
        if self.running:
            print(f"MQTT disconnected: {reason_code}")
        self.mqtt_connected = False
        self.disconnects += 1
        self._refresh_status()

    def init(self):
        if self.deck:
            print("with deck")

            #self.deck.reset()
            self.deck.set_brightness(100)

            self.deck.reset()
            self.deck.set_key_callback(self.key_change_callback)

            self.update_keys()

            # Subscriptions happen in on_connect so they survive reconnects.
            self.attach()
            if self.mqtt_client.is_connected():
                self.on_connect(self.mqtt_client, None, None, 0)
        else:
            print("no deck")

    def on_message(self, client, userdata, msg):
        topic = msg.topic
        if topic.endswith("/brightness"):
            self.update_brightness(int(msg.payload))
        elif topic.endswith("/sleep"):
            self.sleep()
        elif topic.endswith("/wake"):
            self.wake()
        elif topic.endswith("/config"):
            self.update_config(msg.payload)
        elif any(True for x in range(0, self.deck.key_count()) if topic.endswith("/config/{}".format(x))):
            self.update_config_key(msg.payload, int(topic.split('/').pop()))

    # ------------------------------------------------------------------
    # Brightness and configuration
    # ------------------------------------------------------------------

    def update_brightness(self, brightness):
        """Update brightness with validation"""
        try:
            brightness_int = int(brightness)
            if not 0 <= brightness_int <= 100:
                print(f"Warning: Brightness {brightness_int} out of range [0, 100], clamping")
                brightness_int = max(0, min(100, brightness_int))

            self.deck.set_brightness(brightness_int)
            with self.config_lock:
                self.config["brightness"] = brightness_int
            self._save_config()
        except (ValueError, TypeError) as e:
            print(f"Error: Invalid brightness value '{brightness}': {e}")

    def sleep(self):
        self.deck.set_brightness(0)

    def wake(self):
        with self.config_lock:
            brightness = self.config["brightness"]
        self.update_brightness(brightness)

    def update_config(self, payload):
        try:
            config = json.loads(payload)
            with self.config_lock:
                self.config["keys"] = config
            self._save_config()
            self.update_keys()
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON payload: {e}")
        except Exception as e:
            print(f"Error updating config: {e}")

    def update_config_key(self, payload, key):
        try:
            config = json.loads(payload)
            with self.config_lock:
                self.config["keys"][key] = config
            self._save_config()
            if self.page is None:
                self.update_key(key)
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON payload for key {key}: {e}")
        except Exception as e:
            print(f"Error updating key {key}: {e}")

    # ------------------------------------------------------------------
    # Pages
    # ------------------------------------------------------------------

    def _page_keys(self):
        """Key configs for the page that is showing now."""
        count = self.deck.key_count()
        if self.page is None:
            with self.config_lock:
                saved = list(self.config["keys"])
            return pages.main_page_keys(
                saved, count, pages.folder_key_index(os.environ, count),
                enabled=self.pi_folder_enabled)
        return self.pages.get(self.page) or [{}] * count

    def _key_config(self, idx):
        keys = self._page_keys()
        if 0 <= idx < len(keys):
            return keys[idx] or {}
        return {}

    def open_page(self, name):
        self.hold = pages.HoldTracker(on_ready=self._hold_ready)
        self._status_cache = {}
        self.page = name if name in self.pages else None
        self.update_keys()

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def _blank_key(self, key):
        try:
            image = PILHelper.create_key_image(self.deck)
            self.deck.set_key_image(key, PILHelper.to_native_key_format(self.deck, image))
        except Exception as e:
            print(f"Error: Could not clear key {key}: {e}")

    def _render_lines(self, key, lines, background="black"):
        """Draw up to three centered lines on a key: [(text, color, start_size)]."""
        image = PILHelper.create_key_image(self.deck, background=background)
        draw = ImageDraw.Draw(image)
        width, height = image.size
        sizes = [fit_font(draw, text, width - 8, size) for text, _, size in lines]
        heights = [f.size for f in sizes]
        total = sum(heights) + 4 * (len(lines) - 1)
        y = (height - total) // 2
        for (text, color, _), font, h in zip(lines, sizes, heights):
            w = draw.textlength(text, font=font)
            draw.text(((width - w) / 2, y), text, font=font, fill=color)
            y += h + 4
        self.deck.set_key_image(key, PILHelper.to_native_key_format(self.deck, image))

    def _flash(self, key, text, color=(255, 255, 255), restore_after=None):
        try:
            self._render_lines(key, [(text, color, 28)])
        except Exception as e:
            print(f"Error: Could not draw key {key}: {e}")
        if restore_after:
            timer = threading.Timer(restore_after, self._restore_key, args=(key,))
            timer.daemon = True
            timer.start()

    def _restore_key(self, key):
        if self.running:
            self.update_key(key)

    def _stat_value(self, stat):
        """(value text, severity, second line) for a status key."""
        if stat == "link":
            if self.mqtt_connected:
                return "ONLINE", "ok", "%d drops" % self.disconnects
            return "OFFLINE", "bad", "%d drops" % self.disconnects
        if stat == "cpu_temp":
            value = pi_status.cpu_temp_c()
            text = "N/A" if value is None else "%.0f C" % value
            return text, pi_status.temp_quality(value), ""
        if stat == "wifi":
            value = pi_status.wifi_dbm()
            text = "N/A" if value is None else "%d dBm" % value
            return text, pi_status.wifi_quality(value), ""
        if stat == "uptime":
            return pi_status.format_uptime(pi_status.uptime_seconds()), "ok", ""
        if stat == "power":
            text, severity = pi_status.power_summary(pi_status.throttled_flags())
            return text, severity, ""
        return "?", "na", ""

    def _render_status(self, key, key_config):
        value, severity, extra = self._stat_value(key_config.get("stat", ""))
        lines = [
            (key_config.get("label", ""), LABEL_COLOR, 16),
            (value, SEVERITY_COLORS.get(severity, SEVERITY_COLORS["na"]), 30),
        ]
        if extra:
            lines.append((extra, LABEL_COLOR, 14))
        self._status_cache[key] = (value, severity, extra)
        self._render_lines(key, lines)

    def _refresh_status(self):
        """Redraw status keys whose value changed. Safe to call from any thread."""
        if self.page is None or not self.running:
            return
        try:
            for idx, kc in enumerate(self._page_keys()):
                if kc and kc.get("type") == "status":
                    current = self._stat_value(kc.get("stat", ""))
                    if self._status_cache.get(idx) != current:
                        self._render_status(idx, kc)
        except Exception as e:
            print(f"Warning: status refresh failed: {e}")

    def _status_loop(self):
        last_telemetry = time.monotonic()
        while self.running:
            time.sleep(STATUS_REFRESH_SECONDS)
            self._refresh_status()
            if time.monotonic() - last_telemetry >= TELEMETRY_SECONDS:
                last_telemetry = time.monotonic()
                self.publish_telemetry()

    def update_key(self, key):
        key_config = self._key_config(key)
        if not key_config:
            self._blank_key(key)
            return
        if key_config.get("type") == "status":
            try:
                self._render_status(key, key_config)
            except Exception as e:
                print(f"Error: Could not draw status key {key}: {e}")
            return
        icon_string = key_config.get("icon")
        if not icon_string:
            self._blank_key(key)
            return
        key_width, key_height = self.deck.key_image_format()['size']
        try:
            if icon_string.startswith("mdi:"):
                response = requests.get(
                    iconDownloadPath.format(icon_string.split(":").pop()),
                    timeout=ICON_DOWNLOAD_TIMEOUT
                )
                response.raise_for_status()
                icon = response.content
                et = xml.etree.ElementTree.fromstring(response.content)
                if "color" in key_config:
                    color = key_config["color"]
                else:
                    color = DEFAULT_ICON_COLOR
                et.attrib["fill"] = color

                icon = xml.etree.ElementTree.tostring(et)
                icon_image = svg2png(bytestring=icon, output_height=key_height, output_width=key_width, scale=2)
            else:
                icon_image = svg2png(bytestring=icon_string, output_height=key_height, output_width=key_width, scale=2)
            icon = Image.open(io.BytesIO(icon_image))
            key_image = PILHelper.create_key_image(self.deck)
            key_image.paste(icon)
            self.deck.set_key_image(key, PILHelper.to_native_key_format(self.deck, key_image))
        except requests.Timeout:
            print(f"Error: Timeout downloading icon for key {key}")
        except requests.RequestException as e:
            print(f"Error: Failed to download icon for key {key}: {e}")
        except Exception as e:
            print(f"Error: Could not update key {key}: {e}")

    def update_keys(self):
        for idx, c in enumerate(self._page_keys()):
            if c:
                self.update_key(idx)
            else:
                self._blank_key(idx)

    # ------------------------------------------------------------------
    # Key presses
    # ------------------------------------------------------------------

    def _hold_ready(self, key):
        self._flash(key, "RELEASE", (60, 210, 110))

    def _local_key(self, key, key_config, state):
        """Keys handled on the Pi: folders, back, status and commands."""
        key_type = key_config.get("type")
        if key_type == "folder":
            if not state:
                self.open_page(key_config.get("page"))
        elif key_type == "back":
            if not state:
                self.open_page(None)
        elif key_type == "status":
            if state:
                self._status_cache.pop(key, None)
                self._refresh_status()
        elif key_type == "command":
            self._command_key(key, key_config, state)

    def _command_key(self, key, key_config, state):
        hold = float(key_config.get("hold", 0) or 0)
        if hold > 0:
            if state:
                self._flash(key, "HOLD", (255, 190, 40))
                self.hold.press(key, hold)
                return
            if not self.hold.release(key):
                self._flash(key, "HOLD %ds" % int(hold), (255, 190, 40), restore_after=1.0)
                return
        elif state:
            return
        self._send_command(key, key_config)

    def _reboot(self, key):
        print("Reboot requested from the Stream Deck")
        self._flash(key, "REBOOT", (255, 70, 70))
        try:
            self.mqtt_client.publish(STATUS_TOPIC, "offline", qos=1, retain=True)
        except Exception:
            pass
        ok, message = pi_status.reboot()
        if not ok:
            print(f"Reboot failed: {message}")
            self._flash(key, "NO SUDO", (255, 70, 70), restore_after=3.0)
            if self.mqtt_connected:
                self.mqtt_client.publish(STATUS_TOPIC, "online", qos=1, retain=True)

    def _send_command(self, key, key_config):
        if key_config.get("action") == "reboot":
            self._reboot(key)
            return
        topic = key_config.get("topic")
        if not topic:
            print(f"Key {key} has no topic")
            return
        self.mqtt_client.publish(topic, key_config.get("payload", ""), qos=1)
        self._flash(key, "SENT", (60, 210, 110), restore_after=2.0)

    def key_change_callback(self, deck, key, state):
        # Use a scoped-with on the deck to ensure we're the only thread using it
        # right now.
        key_config = self._key_config(key)
        if key_config.get("type") in pages.LOCAL_TYPES:
            self._local_key(key, key_config, state)
            return

        with deck:
            if state == False:
                self.mqtt_client.publish("streamdeck/{}".format(key))
                self.mqtt_client.publish("streamdeck/{}/{}".format(deck.get_serial_number(), key))

            self.mqtt_client.publish("streamdeck/{}/{}".format(key, "down" if state else "up"))
            self.mqtt_client.publish("streamdeck/{}/{}/{}".format(deck.get_serial_number(), key, "down" if state else "up"))
