"""Read Raspberry Pi health values locally. Standard library only.

Every reader returns None when the value is unavailable, so a caller can
show "N/A" without handling exceptions.
"""
import subprocess

THERMAL_PATH = "/sys/class/thermal/thermal_zone0/temp"
WIRELESS_PATH = "/proc/net/wireless"
UPTIME_PATH = "/proc/uptime"
LOADAVG_PATH = "/proc/loadavg"


def _read(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return None


def cpu_temp_c(path=THERMAL_PATH):
    raw = _read(path)
    if raw is None:
        return None
    try:
        return int(raw.strip()) / 1000.0
    except ValueError:
        return None


def wifi_dbm(path=WIRELESS_PATH):
    """Signal level in dBm of the first wireless interface, or None."""
    raw = _read(path)
    if raw is None:
        return None
    for line in raw.splitlines()[2:]:
        fields = line.replace(":", " ").split()
        # iface status link level noise ...
        if len(fields) >= 5:
            try:
                return int(float(fields[3].rstrip(".")))
            except ValueError:
                return None
    return None


def uptime_seconds(path=UPTIME_PATH):
    raw = _read(path)
    if raw is None:
        return None
    try:
        return float(raw.split()[0])
    except (ValueError, IndexError):
        return None


def load_1min(path=LOADAVG_PATH):
    raw = _read(path)
    if raw is None:
        return None
    try:
        return float(raw.split()[0])
    except (ValueError, IndexError):
        return None


REBOOT_COMMAND = ["sudo", "-n", "/usr/bin/systemctl", "reboot"]


def reboot(run=subprocess.run):
    """Reboot the Pi. Needs a passwordless sudoers rule for exactly
    `/usr/bin/systemctl reboot` (see README). Returns (ok, message)."""
    try:
        result = run(REBOOT_COMMAND, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError) as e:
        return False, str(e)
    if result.returncode != 0:
        return False, (result.stderr or result.stdout or "reboot failed").strip()
    return True, ""


def snapshot():
    """Current health values for publishing to Home Assistant."""
    flags = throttled_flags()
    power, _ = power_summary(flags)
    return {
        "cpu_temp": cpu_temp_c(),
        "wifi_dbm": wifi_dbm(),
        "uptime_s": None if uptime_seconds() is None else int(uptime_seconds()),
        "load_1m": load_1min(),
        "power": power,
        "throttled": None if flags is None else hex(flags),
    }


def throttled_flags(run=subprocess.run):
    """Value of `vcgencmd get_throttled` as an int, or None if unavailable."""
    try:
        result = run(["vcgencmd", "get_throttled"], capture_output=True,
                     text=True, timeout=3)
        text = result.stdout.strip()
        if "=" not in text:
            return None
        return int(text.split("=", 1)[1], 16)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def power_summary(flags):
    """Short label and severity ('ok', 'warn', 'bad', 'na') for the throttled bits."""
    if flags is None:
        return "N/A", "na"
    if flags & 0x1:
        return "UNDERVOLT", "bad"
    if flags & 0x4:
        return "THROTTLED", "bad"
    if flags & 0x2 or flags & 0x8:
        return "LIMITED", "warn"
    if flags & 0x10000:
        return "UV SEEN", "warn"
    if flags & 0x20000 or flags & 0x40000 or flags & 0x80000:
        return "WAS LIMITED", "warn"
    return "OK", "ok"


def format_uptime(seconds):
    if seconds is None:
        return "N/A"
    seconds = int(seconds)
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return "%dd %dh" % (days, hours)
    if hours:
        return "%dh %dm" % (hours, minutes)
    return "%dm" % minutes


def wifi_quality(dbm):
    """Severity for a Wi-Fi signal level in dBm."""
    if dbm is None:
        return "na"
    if dbm >= -67:
        return "ok"
    if dbm >= -75:
        return "warn"
    return "bad"


def temp_quality(celsius):
    if celsius is None:
        return "na"
    if celsius < 65:
        return "ok"
    if celsius < 75:
        return "warn"
    return "bad"
