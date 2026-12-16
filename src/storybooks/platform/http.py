import json
import mimetypes
import shutil
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlsplit

from . import assets, auth, tables
from .ports import Error, check, dump


class Server(ThreadingHTTPServer):
    def __init__(self, app):
        self.app = app
        self.slots = threading.BoundedSemaphore(32)
        self.streams = threading.BoundedSemaphore(20)
        self.polls = threading.BoundedSemaphore(6)
        super().__init__((app.settings.host, app.settings.port), Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(False):
            self.shutdown_request(request)
            return
        request.settimeout(35)
        super().process_request(request, address)

    def process_request_thread(self, *args):
        try:
            super().process_request_thread(*args)
        finally:
            self.slots.release()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, data):
        file = isinstance(data, tuple)
        if file:
            path, mime = data
            length = path.stat().st_size
        else:
            mime = "application/json; charset=utf-8"
            length = len(payload := dump(data).encode())
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if file and self.path.startswith("/api/v1/exports/"):
            self.send_header("Content-Disposition", "attachment")
        if not file and "rev" in data:
            self.send_header("ETag", f'"{data["rev"]}"')
        self.end_headers()
        if file:
            with path.open("rb") as src:
                shutil.copyfileobj(src, self.wfile, 65536)
        else:
            self.wfile.write(payload)

    def events(self, app, iid, token):
        check(self.server.streams.acquire(False), 503, "busy")
        try:
            previous = last = None
            while True:
                serial = app.db.hub.serial
                try:
                    with app.db.transaction() as c:
                        i = tables.current(c, iid=iid)
                        tables.member(c, i, auth.session(c, token)["id"])
                except Error:
                    if last is None:
                        raise
                    return
                if last is None:
                    self.send_response(200)
                    self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                if last != i["rev"]:
                    last = i["rev"]
                    self.wfile.write(f'data: {{"rev":{last}}}\n\n'.encode())
                elif serial == previous:
                    self.wfile.write(b": keepalive\n\n")
                self.wfile.flush()
                if i["phase"] == "bound":
                    return
                previous = serial
                app.db.hub.wait(serial, 20)
        finally:
            self.server.streams.release()

    def handle_api(self):
        app = self.server.app
        url = urlsplit(self.path)
        path = unquote(url.path)
        if not path.startswith("/api/"):
            if self.command != "GET":
                raise Error()
            file = assets.safe(app.settings.web_dir, path.lstrip("/") or "index.html")
            if file.suffix not in (".html", ".css", ".js", ".woff2", ".svg"):
                raise Error()
            return self.reply(
                200,
                (
                    file,
                    mimetypes.guess_type(str(file))[0] or "application/octet-stream",
                ),
            )
        token = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if path.startswith("/api/agent/"):
            token = self.headers.get("X-Agent-Token", token)
        if self.command == "GET":
            if path.startswith("/api/v1/instances/") and path.endswith("/events"):
                return self.events(app, path.split("/")[4], token)
            b = dict(parse_qsl(url.query, max_num_fields=50))
        else:
            size = int(self.headers.get("Content-Length", "0"))
            check(0 <= size <= app.settings.max_body_bytes, 413, "body_limit")
            check(not self.headers.get("Transfer-Encoding"), 400, "transfer")
            b = json.loads(self.rfile.read(size)) if size else {}
            check(isinstance(b, dict))
        match = self.headers.get("If-Match")
        limit = path == "/api/agent/work"
        if limit:
            check(self.server.polls.acquire(False), 503, "busy")
        try:
            result = app.request(
                self.command,
                path,
                b,
                token,
                int(match.strip('"')) if match else None,
                self.client_address[0],
                self.headers.get("X-Seat"),
            )
        finally:
            if limit:
                self.server.polls.release()
        self.reply(
            201 if path.endswith("/characters") and self.command == "POST" else 200,
            result,
        )

    def do_GET(self):
        try:
            self.handle_api()
        except Error as e:
            self.reply(e.status, e.body)
        except (
            ValueError,
            TypeError,
            IndexError,
            KeyError,
            AttributeError,
            OverflowError,
            RecursionError,
        ):
            self.reply(422, dict(code="invalid"))
        except sqlite3.IntegrityError:
            self.reply(409, dict(code="conflict"))
        except sqlite3.OperationalError:
            self.reply(503, dict(code="busy"))
        except (ConnectionError, TimeoutError):
            pass
        except OSError:
            self.reply(503, dict(code="storage"))

    do_POST = do_PATCH = do_DELETE = do_GET
