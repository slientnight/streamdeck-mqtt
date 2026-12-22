import os
import socket
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import sdnotify


class SdNotifyTests(unittest.TestCase):
    def test_no_socket_is_a_noop(self):
        os.environ.pop("NOTIFY_SOCKET", None)
        self.assertFalse(sdnotify.ready())
        self.assertFalse(sdnotify.watchdog())

    def test_sends_to_socket(self):
        directory = tempfile.mkdtemp()
        path = os.path.join(directory, "notify.sock")
        server = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
        server.bind(path)
        server.settimeout(2)
        os.environ["NOTIFY_SOCKET"] = path
        try:
            self.assertTrue(sdnotify.watchdog())
            self.assertEqual(server.recv(100), b"WATCHDOG=1")
            self.assertTrue(sdnotify.ready())
            self.assertEqual(server.recv(100), b"READY=1")
        finally:
            os.environ.pop("NOTIFY_SOCKET", None)
            server.close()


if __name__ == "__main__":
    unittest.main()
