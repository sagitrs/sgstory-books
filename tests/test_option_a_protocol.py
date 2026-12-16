import json
import os
import shutil
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from support import FIXTURES, Game, decision, line

from storybooks.engine.catalog import Catalog
from storybooks.platform import auth
from storybooks.platform.http import Server
from storybooks.platform.ports import Error, uid
from storybooks.rulesets.registry import discover

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from keeper.agent_worker import Worker, verify
from keeper.transport import request


class Protocol(Game):
    def setUp(self):
        super().setUp()
        self.setup_table(agent=True, preset=True)
        with self.db.writer() as c:
            self.control = auth.mint(c, "account", "agent")
        self.base = "/api/agent/rooms/" + self.code + "/"
        self.binding = dict(generation=1, instance_id=self.iid)

    def work(self, **b):
        return self.app.request("GET", "/api/agent/work", b, self.control)

    def invite(self):
        return self.post(
            self.t + "/keeper-invitations",
            rev=self.get(self.t)["rev"],
            accountId="account",
            agentId="agent",
        )["id"]

    def answer(self, invite, op="accept"):
        return self.app.request(
            "POST", "/api/agent/invites/" + invite + "/" + op, {}, self.control
        )

    def ready(self):
        self.answer(self.invite())
        self.launch(agent=True)
        self.submit()
        self.issued = self.app.request(
            "POST", self.base + "token", self.binding, self.control
        )
        self.token = self.issued["token"]
        self.inbox = self.app.request("GET", self.base + "inbox", {}, self.token)

    def test_wakeup_and_decline(self):
        before = self.work()
        event = threading.Event()
        wait = self.db.hub.wait

        def waiting(seq, timeout):
            event.set()
            return wait(seq, timeout)

        with patch.object(self.db.hub, "wait", waiting), ThreadPoolExecutor(1) as pool:
            future = pool.submit(self.work, cursor=before["cursor"], wait=5)
            self.assertTrue(event.wait(1))
            key = self.invite()
            self.assertEqual(future.result(1)["invitations"][0]["id"], key)
        self.assertEqual(self.answer(key, "decline")["status"], "declined")
        self.answer(self.invite())
        self.assertEqual(self.work()["assignments"][0]["phase"], "lobby")

    def test_scope_and_fence(self):
        self.ready()
        assignment = self.work()["assignments"][0]
        self.assertEqual(assignment["phase"], "in_game")
        verify(self.app.service.catalog, assignment, self.issued, self.inbox)
        with self.assertRaises(Error):
            verify(
                self.app.service.catalog,
                assignment,
                dict(self.inbox, manual_digest="wrong"),
            )
        with self.assertRaises(Error):
            verify(Catalog([FIXTURES], discover(), base=b"new manual"), assignment)
        self.fails(403, self.app.request, "GET", "/api/agent/work", {}, self.token)
        self.fails(403, self.app.request, "GET", self.base + "inbox", {}, self.control)
        b = dict(self.binding, epoch=assignment["epoch"], requestId=uid())
        self.fails(403, self.app.request, "POST", self.base + "recover", b, self.token)
        self.app.request("POST", self.base + "recover", b, self.control)
        self.fails(
            409,
            self.app.request,
            "POST",
            self.base + "publish",
            dict(
                requestId=uid(),
                epoch=b["epoch"],
                cmd_id=assignment["pending"][0],
                beats=[decision()],
            ),
            self.token,
        )
        self.post(self.t + "/reset", rev=self.get(self.t)["rev"], abandon=True)
        self.fails(403, self.app.request, "GET", self.base + "inbox", {}, self.token)
        self.assertEqual(self.work()["closed"][0]["generation"], 1)

    def live(self):
        server = Server(self.app)
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        ).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return "http://127.0.0.1:" + str(server.server_port)

    def test_worker_provision(self):
        self.ready()
        url = self.live()
        with patch("keeper.agent_worker.Settings.env", return_value=self.settings):
            w = Worker(
                dict(
                    server=url,
                    runner=[
                        sys.executable,
                        "-B",
                        "-c",
                        'import os,pathlib;assert pathlib.Path("AGENTS.md").exists();assert os.environ["STORYBOOKS_CHANNEL_FD"] and "STORYBOOKS_ROOM_TOKEN" not in os.environ',
                    ],
                    accounts=[],
                )
            )
        w.active.add(("account", self.code))
        w.turn(
            dict(id="account", agent="agent", token=self.control),
            self.work()["assignments"][0],
        )
        self.assertEqual(
            json.loads(next(w.root.glob("*.json")).read_text())["state"], "finished"
        )
        self.assertEqual(
            next(w.root.glob("*/AGENTS.md")).read_bytes(),
            self.app.service.build("freeform-book").manual,
        )

    def test_mcp_live(self):
        folder = self.root / "books"
        shutil.copytree(FIXTURES, folder)
        path = folder / "freeform-book/book.json"
        m = json.loads(path.read_text())
        m["ruleset"]["id"] = "coc7_d100"
        path.write_text(json.dumps(m))
        path = path.with_name("cast.json")
        cast = json.loads(path.read_text())
        for t in cast.values():
            t["sheet"].update(hp=8, san=50, mp=12, luck=55)
        path.write_text(json.dumps(cast))
        self.app.service.catalog = Catalog([folder], discover())
        self.setup_table(agent=True)
        self.binding = dict(generation=1, instance_id=self.iid)
        self.base = "/api/agent/rooms/" + self.code + "/"
        self.ready()
        url = self.live()
        env = dict(
            os.environ,
            STORYBOOKS_SERVER_URL=url,
            STORYBOOKS_ROOM_CODE=self.code,
            STORYBOOKS_ROOM_TOKEN=self.token,
        )
        self.assertTrue(request(url, self.token, "/api/health")["ok"])
        with subprocess.Popen(
            [sys.executable, "-B", "keeper/kp_mcp_server.py"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            env=env,
        ) as proc:

            def rpc(method, **params):
                proc.stdin.write(
                    json.dumps(dict(id=1, jsonrpc="2.0", method=method, params=params))
                    + "\n"
                )
                proc.stdin.flush()
                return json.loads(proc.stdout.readline())["result"]

            def tool(name, **args):
                result = rpc("tools/call", name="kp_" + name, arguments=args)
                self.assertFalse(result["isError"], name)
                return json.loads(result["content"][0]["text"])

            try:
                rpc("initialize")
                self.assertEqual(len(rpc("tools/list")["tools"]), 7)
                self.assertIn("world", tool("get_scenario"))

                def fence():
                    inbox = tool("get_inbox")
                    return dict(
                        epoch=inbox["epoch"], cmd_id=inbox["pending_commands"][0]["id"]
                    )

                f = fence()
                tool("update_notes", notesRev=0, patch=dict(text="private"), **f)
                tool("set_masks", worldVersion=0, masks={"*": {"all": "blur"}}, **f)
                tool("reject_action", reason="请重写", **f)
                intent = self.state()["intent"]
                self.post(
                    self.i + "intents/" + intent["id"] + "/actions",
                    op="revise",
                    revision=intent["revision"],
                    baseWorldVersion=1,
                    detail="读书",
                )
                f = fence()
                roll = tool("roll_dice", check={"skill": "luck"}, **f)
                tool(
                    "publish_beats",
                    beats=[line(rollId=roll["rollId"]), decision()],
                    **f,
                )
                self.assertEqual(self.state()["entry"]["card"], roll["card"])
                self.assertNotIn("private", str(self.state()))
            finally:
                proc.stdin.close()
                proc.wait(timeout=3)

    def test_worker_inherited_channel(self):
        import socket

        self.ready()
        with patch("keeper.agent_worker.Settings.env", return_value=self.settings):
            worker = Worker(
                dict(server=self.live(), runner=[], accounts=[], ssh="test")
            )
        env = {}
        with patch.object(
            worker,
            "call",
            side_effect=lambda token, path, b: request(
                worker.url, token, "/api/agent/" + path, b
            ),
        ):
            with worker.channel(env, self.token, "rooms/" + self.code + "/") as fds:
                self.assertNotIn("STORYBOOKS_ROOM_TOKEN", env)
                with socket.socket(fileno=os.dup(fds[0])) as client:
                    client.settimeout(3)
                    with client.makefile("rb") as f:
                        client.sendall(b'["inbox",null]\n')
                        self.assertEqual(
                            json.loads(f.readline())["instance_id"], self.iid
                        )
                        client.sendall(b'["recover",{}]\n')
                        self.assertIn("error", json.loads(f.readline()))

    def test_sse_auth_revision_and_media(self):
        from urllib.request import Request

        from storybooks.platform.settings import opener

        self.ready()
        url = self.live()

        def get(path):
            return opener().open(
                Request(url + path, headers={"Authorization": "Bearer " + self.a}),
                timeout=3,
            )

        state = self.state()
        with get(state["media"][0]["url"]) as r:
            self.assertEqual(r.headers["Cache-Control"], "no-store")
            self.assertIn("白羽", r.read().decode())
        with get("/api/v1/" + self.i + "events") as events:
            self.assertEqual(
                events.readline().decode(), f'data: {{"rev":{state["rev"]}}}\n'
            )
            events.readline()
            self.app.request(
                "POST",
                self.base + "publish",
                dict(
                    requestId=uid(),
                    epoch=self.inbox["epoch"],
                    cmd_id=self.inbox["pending_commands"][0]["id"],
                    beats=[decision(ending="完")],
                ),
                self.token,
            )
            self.assertEqual(
                events.readline().decode(), f'data: {{"rev":{state["rev"] + 1}}}\n'
            )
            self.close()
