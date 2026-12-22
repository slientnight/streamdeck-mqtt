"""Behavior tests for StreamDeckMQTT with the hardware libraries stubbed out.

Needs Pillow (already a dependency). The Stream Deck, MQTT and SVG libraries
are replaced with small fakes so these run on any machine.
"""
import json
import os
import signal
import sys
import tempfile
import types
import unittest

from PIL import Image

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
sys.path.insert(0, SRC)


def install_stubs():
    def module(name, **attrs):
        mod = types.ModuleType(name)
        mod.__dict__.update(attrs)
        sys.modules[name] = mod
        return mod

    class PILHelper:
        @staticmethod
        def create_key_image(deck, background="black"):
            return Image.new("RGB", (72, 72), background)

        @staticmethod
        def to_native_key_format(deck, image):
            return image

    module("StreamDeck")
    module("StreamDeck.DeviceManager", DeviceManager=object)
    module("StreamDeck.ImageHelpers", PILHelper=PILHelper)
    module("paho")
    module("paho.mqtt")
    module("paho.mqtt.client", Client=object)
    sys.modules["paho"].mqtt = sys.modules["paho.mqtt"]
    sys.modules["paho.mqtt"].client = sys.modules["paho.mqtt.client"]
    module("cairosvg", svg2png=lambda **kw: b"")


install_stubs()
import StreamDeckMQTT as sdm  # noqa: E402


class FakeDeck:
    def __init__(self, keys=15):
        self.keys = keys
        self.images = {}
        self.callback = None
        self.is_connected = True

    def key_count(self):
        return self.keys

    def key_image_format(self):
        return {"size": (72, 72)}

    def get_serial_number(self):
        return "SER123"

    def set_brightness(self, value):
        pass

    def reset(self):
        self.images.clear()

    def close(self):
        pass

    def set_key_callback(self, cb):
        self.callback = cb

    def set_key_image(self, key, image):
        self.images[key] = image

    def connected(self):
        return self.is_connected

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeMqtt:
    def __init__(self):
        self.published = []
        self.subscribed = []
        self.on_connect = self.on_disconnect = self.on_message = None
        self.connected = False

    def publish(self, topic, payload=None, qos=0, retain=False):
        self.published.append((topic, payload))

    def subscribe(self, topic):
        self.subscribed.append(topic)

    def is_connected(self):
        return self.connected

    def loop_stop(self):
        pass

    def disconnect(self):
        pass


class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.cwd = os.getcwd()
        os.chdir(tempfile.mkdtemp())
        with open("data.json", "w") as f:
            json.dump({"brightness": 60, "keys": [{"type": "icon", "icon": ""}] * 3}, f)
        self.signal_backup = signal.signal
        signal.signal = lambda *a, **k: None
        os.environ["PI_MONITOR_HOST"] = "streamdeck"
        self.deck = FakeDeck()
        self.mqtt = FakeMqtt()
        self.h = sdm.StreamDeckMQTT(self.mqtt, self.deck)
        self.h.pi_folder_enabled = True

    def tearDown(self):
        self.h.running = False
        signal.signal = self.signal_backup
        os.chdir(self.cwd)

    def press(self, key):
        self.deck.callback(self.deck, key, True)
        self.deck.callback(self.deck, key, False)

    def test_subscriptions_return_after_reconnect(self):
        self.h.on_connect(self.mqtt, None, None, 0)
        first = len(self.mqtt.subscribed)
        self.assertGreater(first, 0)
        self.h.on_disconnect(self.mqtt, None, None, 0)
        self.assertFalse(self.h.mqtt_connected)
        self.h.on_connect(self.mqtt, None, None, 0)
        self.assertEqual(len(self.mqtt.subscribed), first * 2)
        self.assertIn(("streamdeck/status", "online"), self.mqtt.published)

    def test_discovery_published(self):
        self.h.on_connect(self.mqtt, None, None, 0)
        topics = [t for t, _ in self.mqtt.published]
        self.assertIn("homeassistant/binary_sensor/streamdeck_streamdeck/config", topics)

    def test_callbacks_attached(self):
        self.assertEqual(self.mqtt.on_connect, self.h.on_connect)
        self.assertEqual(self.mqtt.on_disconnect, self.h.on_disconnect)

    def test_regular_key_still_publishes(self):
        self.mqtt.published.clear()
        self.h.config["keys"][0] = {"type": "icon", "icon": ""}
        self.press(0)
        self.assertIn(("streamdeck/0", None), self.mqtt.published)

    def test_folder_opens_and_back_returns(self):
        self.assertIsNone(self.h.page)
        self.press(14)
        self.assertEqual(self.h.page, "pi")
        self.mqtt.published.clear()
        self.press(0)
        self.assertIsNone(self.h.page)
        self.assertEqual(self.mqtt.published, [])  # navigation never publishes

    def test_link_status_follows_connection(self):
        self.press(14)
        self.h.on_disconnect(self.mqtt, None, None, 0)
        self.assertEqual(self.h._status_cache[1][0], "OFFLINE")
        self.h.on_connect(self.mqtt, None, None, 0)
        self.assertEqual(self.h._status_cache[1][0], "ONLINE")

    def _stub_reboot(self, ok):
        calls = []
        original = sdm.pi_status.reboot

        def fake():
            calls.append(True)
            return (ok, "" if ok else "sudo: a password is required")
        sdm.pi_status.reboot = fake
        self.addCleanup(setattr, sdm.pi_status, "reboot", original)
        return calls

    def test_reboot_requires_hold(self):
        calls = self._stub_reboot(True)
        self.press(14)  # open the Pi folder
        self.press(14)  # quick tap on the reboot key
        self.assertEqual(calls, [])
        self.deck.callback(self.deck, 14, True)
        self.h.hold._mark_ready(14)  # hold time reached
        self.deck.callback(self.deck, 14, False)
        self.assertEqual(calls, [True])
        self.assertIn(("streamdeck/status", "offline"), self.mqtt.published)

    def test_reboot_without_sudo_reports_back_online(self):
        calls = self._stub_reboot(False)
        self.h.on_connect(self.mqtt, None, None, 0)
        self.press(14)
        self.deck.callback(self.deck, 14, True)
        self.h.hold._mark_ready(14)
        self.mqtt.published.clear()
        self.deck.callback(self.deck, 14, False)
        self.assertEqual(calls, [True])
        self.assertEqual(self.mqtt.published[-1], ("streamdeck/status", "online"))

    def test_telemetry_discovery_and_values(self):
        self.h.on_connect(self.mqtt, None, None, 0)
        topics = [t for t, _ in self.mqtt.published]
        self.assertIn("homeassistant/sensor/streamdeck_streamdeck_wifi_dbm/config", topics)
        self.assertIn("homeassistant/sensor/streamdeck_streamdeck_cpu_temp/config", topics)
        values = [p for t, p in self.mqtt.published if t == "streamdeck/streamdeck/telemetry"]
        self.assertEqual(len(values), 1)
        data = json.loads(values[0])
        for key in ("wifi_dbm", "cpu_temp", "uptime_s", "load_1m", "power"):
            self.assertIn(key, data)

    def test_no_telemetry_while_disconnected(self):
        self.h.on_disconnect(self.mqtt, None, None, 0)
        self.mqtt.published.clear()
        self.h.publish_telemetry()
        self.assertEqual(self.mqtt.published, [])

    def test_folder_disabled(self):
        self.h.pi_folder_enabled = False
        self.mqtt.published.clear()
        self.press(14)
        self.assertIsNone(self.h.page)

    def test_deck_alive_follows_usb(self):
        self.assertTrue(self.h.deck_alive())
        self.deck.is_connected = False
        self.assertFalse(self.h.deck_alive())

    def test_saved_config_not_changed_by_folder_key(self):
        self.assertEqual(self.h.config["keys"][14], {})


if __name__ == "__main__":
    unittest.main()
