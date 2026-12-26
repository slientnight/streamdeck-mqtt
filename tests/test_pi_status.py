import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import pi_status as ps


def write(text):
    f = tempfile.NamedTemporaryFile("w", delete=False)
    f.write(text)
    f.close()
    return f.name


class PiStatusTests(unittest.TestCase):
    def test_cpu_temp(self):
        self.assertAlmostEqual(ps.cpu_temp_c(write("52300\n")), 52.3)
        self.assertIsNone(ps.cpu_temp_c(write("abc")))
        self.assertIsNone(ps.cpu_temp_c("/nonexistent/path"))

    def test_wifi_dbm(self):
        text = ("Inter-| sta-|   Quality        |   Discarded packets\n"
                " face | tus | link level noise |  nwid\n"
                "wlan0: 0000   60.  -52.  -256        0\n")
        self.assertEqual(ps.wifi_dbm(write(text)), -52)
        self.assertIsNone(ps.wifi_dbm(write("a\nb\n")))

    def test_uptime_and_format(self):
        self.assertEqual(ps.uptime_seconds(write("90061.5 1.0")), 90061.5)
        self.assertEqual(ps.format_uptime(90061), "1d 1h")
        self.assertEqual(ps.format_uptime(3700), "1h 1m")
        self.assertEqual(ps.format_uptime(300), "5m")
        self.assertEqual(ps.format_uptime(None), "N/A")

    def test_power_summary(self):
        self.assertEqual(ps.power_summary(0), ("OK", "ok"))
        self.assertEqual(ps.power_summary(0x1), ("UNDERVOLT", "bad"))
        self.assertEqual(ps.power_summary(0x4), ("THROTTLED", "bad"))
        self.assertEqual(ps.power_summary(0x10000), ("UV SEEN", "warn"))
        self.assertEqual(ps.power_summary(None), ("N/A", "na"))

    def test_throttled_flags(self):
        class R:
            stdout = "throttled=0x50005\n"
        self.assertEqual(ps.throttled_flags(lambda *a, **k: R()), 0x50005)

        def boom(*a, **k):
            raise FileNotFoundError()
        self.assertIsNone(ps.throttled_flags(boom))

    def test_reboot_command(self):
        seen = []

        class R:
            returncode = 0
            stdout = stderr = ""

        def run(cmd, **kw):
            seen.append(cmd)
            return R()
        self.assertEqual(ps.reboot(run), (True, ""))
        self.assertEqual(seen, [["sudo", "-n", "/usr/bin/systemctl", "reboot"]])

    def test_reboot_failure(self):
        class R:
            returncode = 1
            stdout = ""
            stderr = "sudo: a password is required\n"
        ok, msg = ps.reboot(lambda *a, **k: R())
        self.assertFalse(ok)
        self.assertIn("password", msg)

        def boom(*a, **k):
            raise FileNotFoundError("sudo")
        self.assertFalse(ps.reboot(boom)[0])

    def test_snapshot_keys(self):
        data = ps.snapshot()
        for key in ("cpu_temp", "wifi_dbm", "uptime_s", "load_1m", "power", "throttled"):
            self.assertIn(key, data)

    def test_quality(self):
        self.assertEqual(ps.wifi_quality(-60), "ok")
        self.assertEqual(ps.wifi_quality(-70), "warn")
        self.assertEqual(ps.wifi_quality(-80), "bad")
        self.assertEqual(ps.temp_quality(50), "ok")
        self.assertEqual(ps.temp_quality(80), "bad")


if __name__ == "__main__":
    unittest.main()
