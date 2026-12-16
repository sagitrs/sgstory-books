import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor

from support import Game, decision, line

from storybooks.engine.spatial import hit
from storybooks.platform.ports import uid


class Turns(Game):
    def test_public_identity_and_placed_inventory(self):
        self.setup_table()
        self.launch()
        s = self.state()
        self.assertEqual(s["profile"], {"name": "墨"})
        self.assertEqual(s["opening"]["cast"], [{"name": "墨", "self": True}])
        self.assertNotIn("opening", self.state(self.k))
        self.assertNotIn("placedItems", s)
        handle = s["items"][0]["handle"]
        self.submit(itemHandle=handle)
        self.assertEqual(self.state()["intent"]["itemHandle"], handle)
        move = dict(seat=self.sa, instance="pen", item="pen", delta=0, position="桌角")
        self.publish(decision(effects={"inventory": [move]}))
        s = self.state()
        self.assertEqual(s["items"], [])
        self.assertEqual(s["placedItems"], [dict(label="笔", count=1, position="桌角")])
        self.fails(409, self.submit, itemHandle=handle)

    def test_claim_race(self):
        self.setup_table(two=True)
        barrier = threading.Barrier(2)

        def claim(token):
            barrier.wait()
            try:
                return self.post(
                    self.i + "characters", token, mode="pregen", templateId="pen"
                )["id"]
            except sqlite3.IntegrityError:
                return None

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(bool(k) for k in pool.map(claim, [self.a, self.b])), 1)

    def test_queue_and_barrier(self):
        self.setup_table(two=True)
        self.launch()
        self.submit()
        q = self.submit(self.b)
        self.assertEqual(q["status"], "queued")
        self.publish(line(), decision())
        self.proceed()
        self.assertEqual(self.state(self.b)["intent"]["status"], "review")
        path = self.i + "intents/" + q["id"] + "/actions"
        self.fails(
            409, self.post, path, self.b, op="reconfirm", baseWorldVersion=1, revision=2
        )
        waiting = self.submit()
        self.assertEqual(waiting["status"], "queued")
        self.proceed(self.b)
        self.post(path, self.b, op="yield", revision=2)
        self.assertEqual(self.state()["intent"]["status"], "active")
        self.assertEqual(
            self.post(path, self.b, op="reconfirm", baseWorldVersion=1, revision=3)[
                "status"
            ],
            "queued",
        )
        self.post(
            path,
            self.b,
            op="revise",
            baseWorldVersion=1,
            revision=4,
            detail="换一种写法",
        )
        self.post(path, self.b, op="withdraw", revision=5)
        self.post(self.i + "keeper/reject", self.k, reason="请重写", **self.fence())
        self.assertEqual(self.state()["intent"]["reason"], "请重写")
        self.assertNotIn("请重写", str(self.state(self.b)))
        self.assertEqual(self.state()["worldVersion"], 1)

    def test_audience_and_recognition(self):
        self.setup_table(two=True)
        self.launch()
        url = self.state()["media"][0]["url"]
        self.app.request("GET", url, token=self.a)
        self.fails(404, self.app.request, "GET", url, token=self.b)
        self.submit()
        grant = {"knowledge": {self.sa: ["word"]}}
        self.fails(422, self.publish, line("蓝宝石", effects=grant), decision())
        self.fails(
            422, self.publish, line("蓝宝石", to=self.sa), decision(effects=grant)
        )
        self.publish(
            line("蓝宝石 白羽", to=self.sa, effects=grant),
            decision(effects={"forget": {self.sa: ["bird"]}}),
        )
        self.assertIn("蓝宝石", str(self.state()))
        self.assertNotIn("蓝宝石", str(self.state(self.b)))
        fresh = self.state()["media"][0]["url"]
        self.proceed(self.b)
        self.assertEqual(self.state()["policyRev"], 1)
        self.assertNotIn("白羽", str(self.state()))
        self.fails(404, self.app.request, "GET", fresh, token=self.a)
        with self.db.transaction() as c:
            self.assertIn(
                "白羽", str([r[0] for r in c.execute("SELECT payload FROM events")])
            )

    def test_idempotency_and_handles(self):
        self.setup_table(two=True)
        self.launch()
        s = self.state()
        path = self.i + "capabilities/" + s["slots"][0]["handle"]
        self.fails(404, self.get, path + "/read", self.b, rev=s["rev"])
        self.assertEqual(self.get(path + "/read", rev=s["rev"])["title"], "回声")
        self.fails(409, self.get, path + "/read", rev=1)
        rid = uid()
        args = dict(input={"words": "回来"}, baseWorldVersion=0, requestId=rid)
        first = self.post(path + "/intents", **args)
        self.assertEqual(first, self.post(path + "/intents", **args))
        args["input"]["words"] = "改"
        self.fails(409, self.post, path + "/intents", **args)
        self.publish(
            decision(
                effects={
                    "extensions": [dict(id="echo", v=1, op="sound", args=dict(on=True))]
                }
            )
        )
        self.assertTrue(self.get(self.i + "keeper/inbox", self.k)["world"]["echoed"])

    def test_interruption_and_order(self):
        self.setup_table(two=True)
        self.launch()
        self.submit()
        self.publish(line(), decision())
        self.proceed(op="interject", text="等等")
        self.proceed(self.b, op="propose", text="写一行")
        wrong = self.fence()
        wrong["extra_cmd_ids"] = []
        self.fails(409, self.post, self.i + "keeper/publish", self.k, beats=[], **wrong)
        self.publish(
            dict(
                type="choice",
                text="选一个",
                to=self.sb,
                options=[dict(id="secret-key", label="翻页")],
            )
        )
        self.fails(403, self.proceed, op="choose", optionHandle="secret-key")
        option = self.state(self.b)["entry"]["options"][0]["handle"]
        self.proceed(self.b, op="choose", optionHandle=option)
        self.fails(422, self.publish, line("蓝宝石"))
        self.publish()
        self.assertEqual(self.state(self.b)["worldVersion"], 1)

    def test_masks(self):
        self.setup_table(two=True)
        self.launch()
        masks = [dict(state=state, shapes=[[5, 5, 2, 2]]) for state in ("blur", "fog")]
        self.assertEqual(hit(dict(masks=masks, hotspots=[]), 5, 5)["state"], "fog")
        self.submit()
        self.publish(
            line(effects={"masks": {self.sa: {"all": "cleared"}}}),
            line(effects={"scene": "shelf"}),
            decision(effects={"scene": "desk"}),
        )
        self.proceed()
        self.assertEqual(self.state()["frame"]["scene"], "书架")
        self.proceed()
        self.assertTrue(self.state()["frame"]["views"][0]["hotspots"])
        self.assertFalse(self.state(self.b)["frame"]["views"][0]["hotspots"])

    def test_paused_reader_barrier_and_private_tail(self):
        self.setup_table(two=True)
        self.launch()
        activity = self.i + "members/" + self.sb + "/activity"
        self.post(activity, self.b, status="paused")
        self.submit()
        self.fails(
            422,
            self.publish,
            line("蓝宝石", effects={"knowledge": {self.sa: ["word"]}}),
            decision(),
        )
        self.publish(line("秘密", to=self.sa), decision())
        self.proceed()
        self.assertEqual(self.state(self.b)["cursor"], 1)
        self.assertEqual(self.submit()["status"], "active")
        self.post(activity, self.b, status="active")
        self.proceed(self.b)
        self.assertNotIn("秘密", str(self.state(self.b)))
        self.proceed(self.b)
        self.assertEqual(self.state(self.b)["cursor"], 3)

    def test_preview_rolls_back_and_rechecks_tail(self):
        self.setup_table()
        self.launch()
        self.submit()
        first = line("蓝宝石", effects={"knowledge": {self.sa: ["word"]}})
        choice = dict(type="response", to=self.sa, text="你看见了什么？")
        tail = decision("蓝宝石")
        preview = self.post(
            self.i + "keeper/preview",
            self.k,
            beats=[first, choice, tail],
            **self.fence(),
        )
        self.assertEqual(len(preview["views"]), 3)
        self.assertNotIn("蓝宝石", str(self.state()))
        self.publish(first, choice, tail)
        self.proceed()
        self.proceed(op="respond", text="蓝宝石")
        self.fails(
            422, self.publish, line(effects={"revokeKnowledge": {self.sa: ["word"]}})
        )
        self.publish(decision(), replace=True)
        self.assertEqual(self.state()["worldVersion"], 1)

    def test_live_mask_edit(self):
        self.setup_table()
        self.launch()
        self.submit()
        self.post(
            self.i + "keeper/set_masks",
            self.k,
            worldVersion=0,
            masks={"*": {"all": "cleared"}},
            **self.fence(),
        )
        self.assertTrue(self.state()["frame"]["views"][0]["hotspots"])
        self.fails(
            409,
            self.post,
            self.i + "keeper/set_masks",
            self.k,
            worldVersion=0,
            masks={},
            **self.fence(),
        )

    def test_concurrent_launch_reset(self):
        self.setup_table(preset=True)
        self.claim(self.a, self.sa, "pen")
        self.post(self.i + "members/" + self.sk + "/ready", self.k, ready=True)
        rev = self.get(self.t)["rev"]
        barrier = threading.Barrier(2)

        def run(path):
            barrier.wait()
            try:
                return self.post(path, rev=rev, op="start")
            except Exception as exc:
                if getattr(exc, "status", None) not in (404, 409):
                    raise

        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(run, [self.t + "/reset", self.i + "transitions"]))
        self.assertEqual(sum(bool(v) for v in outcomes), 1)
        with self.db.transaction() as c:
            self.assertEqual(
                c.execute(
                    "SELECT count(*) FROM book_instances WHERE phase IN ('reading','cover')"
                ).fetchone()[0],
                1,
            )
            self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(), [])
