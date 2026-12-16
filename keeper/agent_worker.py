"""Option A. Invoke a configured stdio model runner in an isolated room directory."""

import argparse
import http.client
import json
import os
import re
import socket
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from storybooks.engine.catalog import Catalog
from storybooks.platform.ports import check, sha, uid
from storybooks.platform.settings import Settings
from storybooks.rulesets.registry import discover

if __package__:
    from .transport import LIMIT, endpoint, request
else:
    from transport import LIMIT, endpoint, request

PINS = (
    "protocol_version",
    "room",
    "generation",
    "instance_id",
    "book_id",
    "book_version",
    "book_digest",
    "ruleset_id",
    "ruleset_version",
    "ruleset_digest",
    "contract_version",
    "manual_digest",
)
ROOM_OPS = {"inbox", "scenario", "publish", "reject", "mask", "notes", "roll"}


def verify(catalog, assignment, *responses):
    check(assignment["protocol_version"] == 2 and all(assignment[k] for k in PINS))
    check(re.fullmatch("[A-Z0-9_-]{3,32}", assignment["room"]))
    pack = catalog.resolve(assignment)
    check(sha(pack.manual) == assignment["manual_digest"])
    for record in responses:
        check(all(record[k] == assignment[k] for k in PINS))
        check(
            record["phase"] == assignment["phase"]
            and record["book_phase"] == assignment["book_phase"]
        )
        if "manualComponents" in record:
            check(tuple(record["manualComponents"]) == pack.components)
    return pack


class PipeResponse:
    def __init__(self, stream):
        self.stream = stream

    def makefile(self, *args):
        return self.stream


def ssh_request(host, port, token, path, body):
    check(
        re.fullmatch("[A-Za-z0-9_][A-Za-z0-9_.@-]*", host)
        and not any(c in token + path for c in "\r\n")
    )
    data = json.dumps(body).encode() if body is not None else b""
    method = "POST" if body is not None else "GET"
    headers = f"{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nX-Agent-Token: {token}\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\nConnection: close\r\n\r\n"
    args = [
        "ssh",
        "-F",
        "/dev/null",
        "-oBatchMode=yes",
        "-oStrictHostKeyChecking=yes",
        "-oControlMaster=no",
        "-oControlPath=none",
        "-oConnectTimeout=10",
        "-W",
        f"127.0.0.1:{port}",
        host,
    ]
    with subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as p:
        timer = threading.Timer(40, p.kill)
        timer.start()
        try:
            p.stdin.write(headers.encode() + data)
            p.stdin.flush()
            response = http.client.HTTPResponse(PipeResponse(p.stdout))
            response.begin()
            raw = response.read(LIMIT + 1)
            check(response.status == 200 and len(raw) <= LIMIT)
            return json.loads(raw)
        finally:
            timer.cancel()
            if p.poll() is None:
                p.kill()


class Worker:
    def __init__(self, config):
        settings = Settings.env()
        self.catalog = Catalog(settings.book_dirs, discover())
        self.root = settings.data_dir / "worker"
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.url = config["server"]
        self.port = endpoint(self.url)
        self.host = config.get("ssh")
        self.runner = config["runner"]
        self.accounts = config["accounts"]
        self.lock = threading.Lock()
        self.active = set()
        self.limit = config.get("concurrency", 2)
        self.pool = ThreadPoolExecutor(max_workers=self.limit)
        self.account_status = {
            a["id"]: dict(
                connected=False,
                last_heartbeat="",
                cursor="",
                active_rooms=[],
                turns_completed=0,
                last_error="",
            )
            for a in self.accounts
        }
        self._write_summary()

    def _write_summary(self):
        with self.lock:
            payload = dict(
                updated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                pid=os.getpid(),
                protocol="option_a_v2",
                server=self.url,
                accounts={k: dict(v) for k, v in self.account_status.items()},
            )
        tmp = self.root / uid()
        with tmp.open("x") as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump(payload, f, ensure_ascii=False, indent=2)
        tmp.replace(self.root / "worker_status.json")

    def call(self, token, path, b=None):
        if self.host:
            return ssh_request(self.host, self.port, token, "/api/agent/" + path, b)
        return request(self.url, token, "/api/agent/" + path, b)

    def status(self, key, state):
        tmp = self.root / uid()
        with tmp.open("x") as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump(dict(state=state, time=int(time.time())), f)
        tmp.replace(self.root / (sha(key) + ".json"))

    def relay(self, sock, token, base):
        with sock, sock.makefile("rb") as reader:
            while line := reader.readline(LIMIT + 1):
                if len(line) > LIMIT:
                    return
                try:
                    op, b = json.loads(line)
                    check(
                        op in ROOM_OPS and (b is None) == (op in ("inbox", "scenario"))
                    )
                    result = self.call(token, base + op, b)
                except Exception:
                    result = dict(error="request_failed")
                sock.sendall(json.dumps(result).encode() + b"\n")

    def invoke(self, folder, assignment, token, base):
        tmp_dir = folder / "tmp"
        tmp_dir.mkdir(mode=0o700, exist_ok=True)
        env = {
            "PATH": os.environ["PATH"],
            "HOME": os.environ.get("HOME", str(folder)),
            "TMPDIR": str(tmp_dir),
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "NO_PROXY": "127.0.0.1,localhost",
            "no_proxy": "127.0.0.1,localhost",
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
            "STORYBOOKS_MCP_SERVER": str(
                Path(__file__).with_name("kp_mcp_server.py").resolve()
            ),
            "STORYBOOKS_ROOM_CODE": assignment["room"],
            "STORYBOOKS_GENERATION": str(assignment["generation"]),
            "STORYBOOKS_EPOCH": str(assignment.get("epoch", 0)),
            "STORYBOOKS_SERVER_URL": self.url,
        }
        for key in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
            "STORYBOOKS_AGY_BIN",
            "STORYBOOKS_MODEL",
            "STORYBOOKS_TURN_TIMEOUT_SEC",
        ):
            if os.environ.get(key):
                env[key] = os.environ[key]
        with self.channel(env, token, base) as fds:
            subprocess.run(
                self.runner,
                cwd=folder,
                env=env,
                pass_fds=fds,
                timeout=300,
                check=True,
                stdin=subprocess.DEVNULL,
            )

    @contextmanager
    def channel(self, env, token, base):
        server, client = socket.socketpair()
        threading.Thread(
            target=self.relay, args=(server, token, base), daemon=True
        ).start()
        with client:
            env["STORYBOOKS_CHANNEL_FD"] = str(client.fileno())
            yield (client.fileno(),)

    def turn(self, account, a):
        key = (account["id"], a["room"])
        try:
            pack = verify(self.catalog, a)
            base = "rooms/" + a["room"] + "/"
            issued = self.call(
                account["token"],
                base + "token",
                dict(generation=a["generation"], instance_id=a["instance_id"]),
            )
            verify(self.catalog, a, issued)
            token = issued["token"]
            inbox = self.call(token, base + "inbox")
            scenario = self.call(token, base + "scenario")
            verify(self.catalog, a, inbox, scenario)
            check(tuple(scenario["manualComponents"]) == pack.components)
            for item in (issued, inbox, scenario):
                check(
                    item["account_id"] == account["id"]
                    and item["agent_id"] == account["agent"]
                )
            check(
                inbox["epoch"] == a["epoch"]
                and [p["id"] for p in inbox["pending_commands"]] == a["pending"]
            )
            folder = self.root / sha(
                [account["id"], account["agent"], *[a[k] for k in PINS]]
            )
            folder.mkdir(mode=0o700, exist_ok=True)
            manual = folder / "AGENTS.md"
            manual.write_bytes(pack.manual)
            check(sha(manual.read_bytes()) == a["manual_digest"])
            latest = self.call(token, base + "inbox")
            verify(self.catalog, a, latest)
            check(
                latest["epoch"] == a["epoch"]
                and [p["id"] for p in latest["pending_commands"]] == a["pending"],
                409,
                "changed",
            )
            self.invoke(folder, a, token, base)
            self.status(key, "finished")
            with self.lock:
                if account["id"] in self.account_status:
                    self.account_status[account["id"]]["turns_completed"] += 1
                    self.account_status[account["id"]]["last_error"] = ""
            self._write_summary()
            print(
                f"[turn] ok account={account['id']} room={a['room']} gen={a['generation']} book={a['book_id']}",
                flush=True,
            )
        except Exception as e:
            self.status(key, type(e).__name__)
            with self.lock:
                if account["id"] in self.account_status:
                    self.account_status[account["id"]]["last_error"] = type(e).__name__
            self._write_summary()
            print(
                f"[turn] err account={account['id']} room={a['room']} err={type(e).__name__}",
                flush=True,
            )
        finally:
            with self.lock:
                self.active.discard(key)

    def poll(self, account):
        cursor = ""
        while True:
            try:
                snap = self.call(account["token"], f"work?cursor={cursor}&wait=25")
                check(
                    snap["protocol_version"] == 2
                    and snap["account_id"] == account["id"]
                    and snap["agent_id"] == account["agent"]
                )
                cursor = snap["cursor"]
                for a in snap["invitations"]:
                    try:
                        verify(self.catalog, a)
                        self.call(
                            account["token"], "invites/" + a["id"] + "/accept", {}
                        )
                        print(
                            f"[invite] accepted account={account['id']} room={a['room']} book={a['book_id']}",
                            flush=True,
                        )
                    except Exception as exc:
                        self.status((account["id"], a.get("room")), type(exc).__name__)
                        print(
                            f"[invite] err account={account['id']} room={a.get('room')} err={type(exc).__name__}",
                            flush=True,
                        )
                for a in snap["assignments"]:
                    if (
                        a["phase"] != "in_game"
                        or a["book_phase"] != "reading"
                        or not a["pending"]
                    ):
                        continue
                    key = (account["id"], a["room"])
                    with self.lock:
                        if key in self.active or len(self.active) >= self.limit:
                            continue
                        self.active.add(key)
                        self.pool.submit(self.turn, account, a)
                with self.lock:
                    st = self.account_status[account["id"]]
                    st["connected"] = True
                    st["last_heartbeat"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    st["cursor"] = cursor[:24]
                    st["active_rooms"] = [a["room"] for a in snap["assignments"]]
                    st["last_error"] = ""
                self._write_summary()
                self.status(account["id"], "polling")
            except Exception as e:
                with self.lock:
                    st = self.account_status[account["id"]]
                    st["connected"] = False
                    st["last_error"] = type(e).__name__
                self._write_summary()
                self.status(account["id"], type(e).__name__)
                print(
                    f"[poll] err account={account['id']} err={type(e).__name__}",
                    flush=True,
                )
                time.sleep(5)

    def run(self):
        with ThreadPoolExecutor(max_workers=len(self.accounts)) as polls:
            list(polls.map(self.poll, self.accounts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path)
    Worker(json.loads(parser.parse_args().config.read_text())).run()
