"""Where the shared real Chrome's DevTools port is, for every tool that drives it.

The port listens on the host's loopback only. From a container it is reached at host.docker.internal,
dialled by IP because Chrome refuses a Host header that is a name; on the host itself, at 127.0.0.1.
CHROME_CDP=http://ADDRESS:PORT overrides. Every connection names its room to the gate in front of
Chrome (the household repo's tools/chrome_gate.py), which cannot read a container process's
environment: a header on the HTTP calls, ?room= on a tab's websocket.
"""
import json
import os
import socket
import urllib.parse
import urllib.request

PORT = 9334
ROOM_VARS = ("HOUSEHOLD_SPAWNING_ROOM_NAME", "LC_HOUSEHOLD_ROOM", "HOUSEHOLD_ROOM")
DEFAULT_ROOM = "cryptic-crosswords"


def room():
    return next((os.environ[v] for v in ROOM_VARS if os.environ.get(v)), DEFAULT_ROOM)


def base():
    if os.environ.get("CHROME_CDP"):
        return os.environ["CHROME_CDP"].rstrip("/")
    try:
        host = socket.gethostbyname("host.docker.internal")
    except OSError:
        host = "127.0.0.1"
    return f"http://{host}:{PORT}"


def http(path, method="GET", timeout=15):
    """The bytes Chrome answers to one DevTools HTTP call (/json, /json/new, /json/close/ID)."""
    req = urllib.request.Request(base() + path, method=method, headers={"X-Household-Room": room()})
    with urllib.request.urlopen(req, timeout=timeout) as reply:
        return reply.read()


def websocket_url(tab):
    """A tab's debugger websocket, naming the room. Only the path of the URL Chrome gives is kept: its
    address is the one Chrome sees behind the gate, not the one dialled."""
    path = urllib.parse.urlsplit(tab["webSocketDebuggerUrl"]).path
    netloc = urllib.parse.urlsplit(base()).netloc
    return f"ws://{netloc}{path}?" + urllib.parse.urlencode({"room": room()})


def pages():
    return [t for t in json.loads(http("/json")) if t.get("type") == "page"]
