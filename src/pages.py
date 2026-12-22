"""Key pages (folders) and hold-to-confirm logic. Standard library only."""
import socket
import threading

FOLDER_KEY_ENV = "STREAMDECK_PI_FOLDER_KEY"
LOCAL_TYPES = ("folder", "back", "status", "command")


def default_pi_page(key_count, host):
    """The built-in Pi status page. Key 0 goes back; the last key reboots."""
    page = [{} for _ in range(key_count)]
    if key_count < 6:
        return page
    page[0] = {"type": "back", "icon": "mdi:arrow-left", "color": "white"}
    page[1] = {"type": "status", "stat": "link", "label": "LINK"}
    page[2] = {"type": "status", "stat": "cpu_temp", "label": "TEMP"}
    page[3] = {"type": "status", "stat": "wifi", "label": "WIFI"}
    page[4] = {"type": "status", "stat": "uptime", "label": "UPTIME"}
    page[5] = {"type": "status", "stat": "power", "label": "POWER"}
    page[key_count - 1] = {
        "type": "command",
        "icon": "mdi:restart",
        "color": "red",
        "hold": 2.0,
        "label": "REBOOT",
        "topic": "homeassistant/update/%s/command" % host,
        "payload": "restart",
    }
    return page


def folder_key():
    return {"type": "folder", "page": "pi", "icon": "mdi:raspberry-pi", "color": "green"}


def monitor_host(environ):
    return environ.get("PI_MONITOR_HOST") or socket.gethostname()


def folder_key_index(environ, key_count):
    """Index for the folder key on the main page. Default: the last key."""
    raw = environ.get(FOLDER_KEY_ENV)
    if raw is not None:
        try:
            idx = int(raw)
            if 0 <= idx < key_count:
                return idx
        except ValueError:
            pass
    return key_count - 1


def main_page_keys(config_keys, key_count, folder_idx, enabled=True):
    """Main page keys with the Pi folder key added when that slot is empty.

    The user's saved keys are never changed; this returns a new list.
    """
    keys = list(config_keys) + [{}] * max(0, key_count - len(config_keys))
    keys = keys[:key_count]
    if enabled and not keys[folder_idx]:
        keys[folder_idx] = folder_key()
    return keys


class HoldTracker:
    """Press-and-hold confirmation. The action only runs if the key is held
    for `seconds`. `on_ready(key)` fires once when the hold time is reached
    (use it to show 'release now'); `release(key)` returns True when the
    release counts as confirmed."""

    def __init__(self, on_ready=None, timer_factory=threading.Timer):
        self._on_ready = on_ready
        self._timer_factory = timer_factory
        self._lock = threading.Lock()
        self._state = {}

    def press(self, key, seconds):
        timer = self._timer_factory(seconds, self._mark_ready, args=(key,))
        timer.daemon = True
        with self._lock:
            old = self._state.pop(key, None)
            if old and old["timer"]:
                old["timer"].cancel()
            self._state[key] = {"ready": False, "timer": timer}
        timer.start()

    def _mark_ready(self, key):
        with self._lock:
            entry = self._state.get(key)
            if not entry:
                return
            entry["ready"] = True
        if self._on_ready:
            self._on_ready(key)

    def release(self, key):
        with self._lock:
            entry = self._state.pop(key, None)
        if not entry:
            return False
        if entry["timer"]:
            entry["timer"].cancel()
        return entry["ready"]
