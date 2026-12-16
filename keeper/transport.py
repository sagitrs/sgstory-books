"""One outbound channel per request. The optional supervisor pipe is inherited."""

import json
import os
import socket
import urllib.parse
import urllib.request

from storybooks.platform.settings import opener

LIMIT = 2**20


def endpoint(url):
    u = urllib.parse.urlsplit(url)
    if (
        u.scheme != "http"
        or u.hostname not in ("localhost", "127.0.0.1")
        or u.path not in ("", "/")
        or u.username
        or u.query
        or u.fragment
    ):
        raise ValueError("expected loopback HTTP")
    return u.port or 80


def request(url, token, path, body=None):
    endpoint(url)
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url.rstrip("/") + path,
        data,
        {"X-Agent-Token": token, "Content-Type": "application/json"},
    )
    with opener().open(req, timeout=35) as response:
        raw = response.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("response limit")
        return json.loads(raw)


def room_transport():
    if os.getenv("STORYBOOKS_CHANNEL_UNIX"):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(40)
        sock.connect(os.environ["STORYBOOKS_CHANNEL_UNIX"])
        reader = sock.makefile("rb")

        def call(suffix, body):
            sock.sendall(json.dumps([suffix, body]).encode() + b"\n")
            return json.loads(reader.readline(LIMIT + 1))

        return call
    if os.getenv("STORYBOOKS_CHANNEL_FD"):
        sock = socket.socket(fileno=int(os.environ["STORYBOOKS_CHANNEL_FD"]))
        sock.settimeout(40)
        reader = sock.makefile("rb")

        def call(suffix, body):
            sock.sendall(json.dumps([suffix, body]).encode() + b"\n")
            return json.loads(reader.readline(LIMIT + 1))

        return call
    url = os.environ["STORYBOOKS_SERVER_URL"]
    room = os.environ["STORYBOOKS_ROOM_CODE"]
    token = os.environ["STORYBOOKS_ROOM_TOKEN"]
    return lambda suffix, body: request(
        url, token, "/api/agent/rooms/" + room + "/" + suffix, body
    )
