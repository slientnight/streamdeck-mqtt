import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pages


class FakeTimer:
    instances = []

    def __init__(self, seconds, fn, args=()):
        self.fn, self.args, self.cancelled, self.started = fn, args, False, False
        self.daemon = False
        FakeTimer.instances.append(self)

    def start(self):
        self.started = True

    def cancel(self):
        self.cancelled = True

    def fire(self):
        if not self.cancelled:
            self.fn(*self.args)


class PagesTests(unittest.TestCase):
    def test_default_page_layout(self):
        page = pages.default_pi_page(15, "streamdeck")
        self.assertEqual(len(page), 15)
        self.assertEqual(page[0]["type"], "back")
        self.assertEqual(page[14]["type"], "command")
        self.assertEqual(page[14]["topic"], "homeassistant/update/streamdeck/command")
        self.assertEqual(page[14]["payload"], "restart")
        self.assertGreater(page[14]["hold"], 0)

    def test_small_deck_gets_empty_page(self):
        self.assertEqual(pages.default_pi_page(4, "x"), [{}, {}, {}, {}])

    def test_folder_key_only_in_empty_slot(self):
        keys = [{"type": "icon", "icon": "mdi:x"}] * 14
        out = pages.main_page_keys(keys, 15, 14)
        self.assertEqual(out[14]["type"], "folder")
        self.assertEqual(len(keys), 14)  # input untouched
        taken = [{}] * 14 + [{"type": "icon", "icon": "mdi:y"}]
        self.assertEqual(pages.main_page_keys(taken, 15, 14)[14]["icon"], "mdi:y")

    def test_folder_can_be_disabled(self):
        self.assertEqual(pages.main_page_keys([], 15, 14, enabled=False)[14], {})

    def test_folder_key_index(self):
        self.assertEqual(pages.folder_key_index({}, 15), 14)
        self.assertEqual(pages.folder_key_index({"STREAMDECK_PI_FOLDER_KEY": "12"}, 15), 12)
        self.assertEqual(pages.folder_key_index({"STREAMDECK_PI_FOLDER_KEY": "99"}, 15), 14)
        self.assertEqual(pages.folder_key_index({"STREAMDECK_PI_FOLDER_KEY": "x"}, 15), 14)

    def test_hold_short_press_is_not_confirmed(self):
        FakeTimer.instances.clear()
        ready = []
        h = pages.HoldTracker(on_ready=ready.append, timer_factory=FakeTimer)
        h.press(3, 2.0)
        self.assertFalse(h.release(3))
        self.assertTrue(FakeTimer.instances[0].cancelled)
        self.assertEqual(ready, [])

    def test_hold_long_press_is_confirmed(self):
        FakeTimer.instances.clear()
        ready = []
        h = pages.HoldTracker(on_ready=ready.append, timer_factory=FakeTimer)
        h.press(3, 2.0)
        FakeTimer.instances[0].fire()
        self.assertEqual(ready, [3])
        self.assertTrue(h.release(3))
        self.assertFalse(h.release(3))  # second release does nothing


if __name__ == "__main__":
    unittest.main()
