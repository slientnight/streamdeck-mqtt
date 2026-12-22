"""Minimal systemd notify client (READY and WATCHDOG). Standard library only.

Does nothing when not started by systemd with Type=notify, so it is safe to
call everywhere.
"""
import os
import socket


def _send(message):
    path = os.environ.get("NOTIFY_SOCKET")
    if not path:
        return False
    if path.startswith("@"):
        path = "\0" + path[1:]
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.connect(path)
            sock.sendall(message.encode())
        return True
    except OSError:
        return False


def ready():
    return _send("READY=1")


def watchdog():
    return _send("WATCHDOG=1")
