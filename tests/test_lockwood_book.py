"""Public Lockwood pack contract and end-to-end tests. No PoC or private books needed."""

import hashlib
import json
import sys
import unittest
import zipfile
from pathlib import Path

from support import Game, decision, line
from storybooks.engine.catalog import Catalog
from storybooks.engine.contracts import digest, freeze
from storybooks.engine.spatial import hit
from storybooks.platform.ports import Error, sha
from storybooks.rulesets.registry import discover

BOOKS = Path(__file__).resolve().parents[1] / "books"
BOOK = "lockwood-manor"
INVENTORY = "e490b3e1e08071f3cf1911b4eae27e3f112667c3aeb9b57096980671339fc1a4"
GEOMETRY = "cf801c5caefd301de43e07a4ef88eb9b40b71473c76e8352dcd469e8a052eb6c"


def effect(op, capability="expedition", **args):
    return dict(id=capability, v=1, op=op, args=args)


def step(seat, action="act", **args):
    return effect("step", seat=seat, action=action, **args)


class Inventory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog([BOOKS], discover())
        cls.pack = cls.catalog.build(BOOK)

    def test_artwork(self):
        pack = self.pack
        root = pack.root / "assets"
        files = sorted(root.rglob("*.webp"))
        self.assertEqual(len(files), 179)
        self.assertEqual(sum(p.stat().st_size for p in files), 28030188)
        by_path = {a["path"]: a for a in pack.assets.values()}
        self.assertEqual(len(by_path), 180)
        inventory = hashlib.sha256()
        for p in files:
            data = p.read_bytes()
            art = by_path[p.relative_to(pack.root).as_posix()]
            h = hashlib.sha256(data).hexdigest()
            self.assertEqual(art["sha256"], h)
            self.assertEqual(art["mime"], "image/webp")
            self.assertEqual(data[8:12], b"WEBP")
            self.assertGreater(min(art["width"], art["height"]), 0)
            inventory.update(f"scenarios/lockwood/assets/{p.relative_to(root).as_posix()}\t{h}\n".encode())
        self.assertEqual(inventory.hexdigest(), INVENTORY)
        self.assertEqual(pack.assets["briar"]["mime"], "image/svg+xml")
        self.assertEqual(
            {aid for aid, art in pack.assets.items() if art["public"]},
            {"cover", "briar"} | {"portrait_" + who for who in pack.cast},
        )
        for art in pack.assets.values():
            if not art["public"]:
                self.assertIn(art["requires"], pack.world["secrets"])

    def test_build(self):
        p = self.pack
        self.assertEqual(p.pins["book_version"], "2.0.0")
        self.assertEqual(p.pins["book_digest"], digest(p.root))
        self.assertEqual(p.pins["ruleset_id"], "cairn_d100")
        self.assertEqual(p.pins["ruleset_version"], "1.0.0")
        self.assertIs(self.catalog.resolve(p.pins), p)
        for pin in ("book_digest", "ruleset_digest", "manual_digest"):
            with self.assertRaises(Error):
                self.catalog.resolve({**p.pins, pin: "stale"})
        self.assertNotIn("雾港剧社", p.manual.decode())
        self.assertEqual(len(p.components), 3)
        self.assertEqual(p.manifest["chargen"]["policy"], "pregen_only")
        self.assertEqual(set(p.cast), {"erin", "roland", "cecilia", "thomas"})
        for card in p.cast.values():
            self.assertEqual(freeze(p.system.validate(card["sheet"], (), {})), card["sheet"])
        module = sys.modules[type(p.hooks).__module__]
        self.assertEqual(module.START, p.world["facts"])
        self.assertEqual(module.OPENING, p.world["opening"])
        self.assertEqual(module.SUBJECTS, p.world["subjects"])
        self.assertEqual(module.SPIRITS, p.world["spirits"])
        self.assertEqual(module.EXITS, {k: s["exits"] for k, s in p.world["scenes"].items()})
        self.assertEqual(module.MASKS, {
            k: {m["id"]: m["group"] for v in s["views"].values() for m in v["masks"]}
            for k, s in p.world["scenes"].items() if any(v["masks"] for v in s["views"].values())
        })

    def test_geometry(self):
        p = self.pack
        scenes = p.world["scenes"]
        self.assertEqual(len(scenes), 19)
        self.assertTrue({"1_gate", "3a_south_lawn", "3b_gardens", "13_private_chambers",
                         "18_tomb"} <= scenes.keys())
        geometry = []
        for key, scene in sorted(scenes.items(), key=lambda x: x[1]["sourceId"]):
            for other, portal in scene["exits"].items():
                self.assertEqual(scenes[other]["exits"][key], portal)
            self.assertEqual(tuple(scene["views"]), ("north", "east", "south", "west"))
            for d, v in scene["views"].items():
                src = scene["sourceId"]
                self.assertEqual(p.assets[v["asset"]]["path"], f"assets/spatial/{src}/{d}.webp")
                for obj in v["masks"] + v["hotspots"]:
                    for x, y, rx, ry in obj["shapes"]:
                        self.assertTrue(0 <= x <= 100 and 0 <= y <= 100)
                        self.assertTrue(0 < rx <= 100 and 0 < ry <= 100)
                for m in v["masks"]:
                    self.assertEqual(hit(v, *m["shapes"][0][:2])["state"], "blur")
                geometry.append([
                    src, d,
                    [[m[k] for k in ("id", "group", "state", "shapes", "radius", "softness")]
                     for m in v["masks"]],
                    [[h["id"], h["shapes"][0]] for h in v["hotspots"]],
                ])
        self.assertEqual(len(geometry), 76)
        self.assertEqual(sha(geometry), GEOMETRY)
        self.assertEqual(len(p.world["mirrors"]), 10)
        self.assertEqual(sum("normal" in v for v in p.world["mirrors"].values()), 8)
        self.assertEqual(
            {aid for aid in p.assets if aid.startswith("inspection_")},
            {"inspection_top_down", "inspection_from_west", "inspection_from_east"},
        )


class Manor(Game):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog([BOOKS], discover())
        cls.pack = cls.catalog.build(BOOK)

    def setUp(self):
        super().setUp()
        self.app.service.catalog = self.catalog

    def start(self, *names):
        room = self.post("tables", bookId=BOOK, title="庄园", displayName="甲")
        self.sa = room["seat"]
        self.t = "tables/" + room["code"]
        self.i = "instances/" + room["instanceId"] + "/"
        self.assertEqual(self.state()["phase"], "cover")
        self.tokens = [self.a, self.b, self.session(), self.session()][:len(names)]
        self.seats = [self.sa]
        for token, name in zip(self.tokens[1:], names[1:]):
            self.seats.append(self.post(self.t + "/join", token, displayName="读者" + name)["seat"])
        self.sk = self.post(self.t + "/join", self.k, role="keeper", displayName="主持")["seat"]
        self.transition("open")
        self.assertEqual(self.state()["phase"], "synopsis")
        self.transition("cast")
        self.assertEqual(self.state()["phase"], "casting")
        roster = self.get(self.i + "cast")
        self.assertEqual(len(roster["cards"]), 4)
        self.fails(422, self.post, self.i + "characters", mode="custom")
        for token, seat, name in zip(self.tokens, self.seats, names):
            self.claim(token, seat, name)
            bg = self.pack.cast[name]["binding"]["background"]
            self.assertNotIn(bg, str(roster))
            self.assertNotIn(bg, str(self.state(token)))
        self.post(self.i + "members/" + self.sk + "/ready", self.k, ready=True)
        self.transition("start")
        for token, name in zip(self.tokens, names):
            state = self.state(token)
            self.assertEqual(state["phase"], "reading")
            self.assertEqual(state["background"], self.pack.cast[name]["binding"]["background"])
            self.assertEqual(len(state["items"]), 5)
            for _ in self.pack.world["opening"][1:]:
                self.proceed(token)
            self.assertEqual(self.state(token)["entry"]["kind"], "decision")

    def beat(self, *extensions, text="雾中传来细响。", **effects):
        self.submit()
        self.publish(decision(text, effects=dict(effects, extensions=list(extensions))))

    def facts(self):
        return self.get(self.i + "keeper/inbox", self.k)["world"]

    def slot(self, name, token=None):
        return next((s for s in self.state(token)["slots"] if s["slot"] == name), None)

    def test_four_cast_and_ending(self):
        self.start("erin", "roland", "cecilia", "thomas")
        self.assertEqual(self.state()["frame"]["sceneId"], "1_gate")
        self.assertIn("qualified_herbalist", self.facts()["party"][self.sa]["tags"])
        self.submit()
        self.publish(decision("归途", ending="晨雾散尽。", effects=dict(facts=dict(ending="撤离"))))
        self.assertEqual(self.state()["phase"], "epilogue")
        for token in self.tokens:
            self.close(token, stampId="briar")
        self.close(self.k)
        self.assertEqual(self.state()["phase"], "bound")
        self.check_exports()

    def check_exports(self, token=None, hidden=""):
        path = "editions/" + self.get("editions", token)["editions"][0]["id"]
        self.assertTrue(self.get(path, token)["allowDownload"])
        for fmt in ("json", "html", "pptx"):
            job = self.post(path + "/exports", token, format=fmt)["jobId"]
            file, _ = self.get("exports/" + job + "/file", token)
            if fmt == "pptx":
                with zipfile.ZipFile(file) as z:
                    self.assertIsNone(z.testzip())
                    data = b"".join(z.read(p) for p in z.namelist() if p.startswith("ppt/slides/slide"))
            else:
                data = file.read_bytes()
            if fmt == "json":
                self.assertEqual(json.loads(data)["credits"], self.pack.attribution)
            for author in ("Yochai Gal", "Adam Hensley", "Yossi Krausz", "Derek B.", "Cairn Press",
                           "雾港剧社", "CC BY-SA 4.0"):
                self.assertIn(author.encode(), data, (fmt, author))
            if hidden:
                self.assertNotIn(hidden.encode(), data)


    def test_cycle_light_sickness_and_cures(self):
        self.start("erin", "roland")
        a, b = self.seats
        self.assertEqual(self.slot("stage-top-bar")["text"], "探索 第1轮 · 日光")
        self.beat(step(a), effect("light", time="night", lamp=True))
        self.assertEqual(self.slot("stage-top-bar")["text"], "探索 第1轮 · 提灯")
        self.assertIn("已行动", self.slot("stage-top-bar")["badges"])
        self.assertEqual(self.slot("ambient-chrome")["tone"], "lamp")
        self.assertIn("提灯", self.state()["frame"]["views"][0]["alt"])
        self.submit()
        for ext in (step(a), effect("tick"), effect("light", chandelier=True)):
            self.fails(422, self.publish, decision(effects=dict(extensions=[ext])))
        self.publish(decision(effects=dict(extensions=[
            effect("tick", passes=b), effect("moss", seat=b),
            effect("hours", value=23), effect("light", dark=True),
        ])))
        self.assertEqual(self.facts()["cycle"], 1)
        self.assertIn("苔病感染", self.slot("stage-top-bar", self.b)["badges"])
        self.assertNotIn("苔病感染", self.slot("stage-top-bar")["badges"])
        self.beat(effect("moss", seat=b), effect("hours", value=1))
        self.assertIn("咳出蓝苔", self.slot("stage-top-bar", self.b)["badges"])

        def cure(seat, **kw):
            return effect("cure", seat=seat, patient=b, healthy_relative=True, **kw)

        self.submit()
        self.fails(422, self.publish, decision(effects=dict(extensions=[cure(a)])))
        grant = {"*": ["cure"]}
        self.fails(422, self.publish, decision(effects=dict(knowledge=grant, extensions=[cure(b)])))
        self.publish(decision(effects=dict(knowledge=grant, extensions=[cure(a)])))
        self.assertEqual(self.facts()["sick"], {})
        self.beat(effect("moss", seat=b), cure(b, outside_herbalist=True))
        self.assertEqual(self.facts()["sick"], {})
        self.beat(effect("moss", seat=b), effect("hours", value=720))
        self.assertIn("窒息死亡", self.slot("stage-top-bar", self.b)["badges"])
        self.submit()
        self.fails(422, self.publish, decision(effects=dict(extensions=[cure(a)])))

    def layer_files(self, direction, token=None):
        view = next(v for v in self.state(token)["frame"]["views"] if v["dir"] == direction)
        return [self.app.request("GET", v["url"], token=token or self.a)[0].name
                for v in view["layers"]]

    def walk(self, *rooms):
        for room in rooms:
            self.beat(step(self.sa, "move", passes=",".join(self.seats[1:])) if len(self.seats) > 1
                      else step(self.sa, "move"), scene=room)

    def test_doors_passage_and_quests(self):
        self.start("erin")
        seat = self.sa
        milo = effect("deliver", "commissions", seat=seat, hook="milo")
        ravens = effect("deliver", "commissions", seat=seat, hook="ravens", outbreak_stopped=True)
        self.submit()
        for ext in (milo, ravens):
            self.fails(422, self.publish, decision(effects=dict(extensions=[ext])))
        self.fails(422, self.publish, decision(effects=dict(scene="13_private_chambers")))
        self.publish(decision(effects=dict(scene="3a_south_lawn", extensions=[step(seat, "front")])))
        self.assertIn("front.webp", self.layer_files("north"))
        self.walk("3b_gardens")
        self.assertIn("inside.webp", self.layer_files("south"))
        self.walk("4_ballroom", "8_western_hall", "11_hall_of_rooms")
        self.beat(step(seat, "force", lock="yellow"))
        self.beat(step(seat, "diary"), scene="16_yellow_room")
        self.assertIn("小日记", str(self.state()["items"]))
        self.assertNotIn("book.webp", self.layer_files("west"))
        self.submit()
        self.fails(422, self.publish, decision(effects=dict(extensions=[milo])))
        self.publish(decision(effects=dict(knowledge={seat: ["anna.escape"]}, extensions=[milo])))
        self.assertEqual(self.facts()["awards"], {"milo": 100})
        self.assertFalse(self.facts()["ravens"])
        self.beat(ravens, knowledge={seat: ["cure"]})
        self.assertTrue(self.facts()["favor"])
        self.assertEqual(self.facts()["awards"], {"milo": 100, "ravens": 500})
        self.assertEqual(str(self.slot("drawer-tab")).count("已交付"), 2)
        self.walk("11_hall_of_rooms", "15_blue_room")
        self.beat(step(seat, "mirror"))
        self.assertIn("mirror.webp", self.layer_files("north"))
        self.walk("13_private_chambers")
        self.assertIn("shelf.webp", self.layer_files("south"))
        self.assertIsNone(self.slot("inspector-modal"))
        self.submit()
        self.fails(422, self.publish, decision(effects=dict(extensions=[ravens])))

    def test_reflection_handles_angles_revocation(self):
        self.start("erin")
        a = self.sa
        self.assertIsNone(self.slot("viewport-action"))
        self.fails(404, self.get, self.i + "capabilities/reflection/read", rev=1)
        self.beat(step(a, "front"), scene="3a_south_lawn")
        self.walk("3b_gardens", "4_ballroom", "12_dining_room", "11_hall_of_rooms",
                  "17_library", "13_private_chambers")
        self.beat(step(a, "shard"))
        self.assertIsNone(self.slot("inspector-modal"))
        self.assertNotIn("shard.webp", self.layer_files("west"))
        self.beat(
            effect("heal", "reflection", seat=a), effect("light", dark=True),
            effect("entity", who="marius", room="8_western_hall", zone="corner"),
            effect("entity", who="infected", room="8_western_hall", zone="east"),
            effect("entity", who="mossling", room="5_kitchen", hidden=True),
        )
        self.assertIn("live.webp", self.layer_files("south"))
        self.assertEqual(self.slot("viewport-action")["label"], "窥镜")
        picker = self.slot("inspector-modal")
        self.assertEqual(picker["component"], "plate-picker")
        self.assertEqual(len(picker["options"]), 11)
        path = self.i + "capabilities/" + picker["handle"] + "/read"
        rev = self.state()["rev"]
        prior = self.facts()
        west = []
        for o in picker["options"]:
            self.assertNotIn(o["group"], {"工坊", "蓝房"})
            response = self.get(path, rev=rev, target=o["handle"], angle=o["angle"])
            self.assertEqual(response["title"], o["group"])
            frame = response["frame"]
            self.assertNotIn("asset", frame)
            self.assertIn("alt", frame)
            self.assertIn("layers", frame)
            self.assertTrue(frame["url"].startswith("/api/v1/media/"))
            media, mime = self.app.request("GET", frame["url"], token=self.a)
            self.assertEqual(mime, "image/webp")
            if o["group"] == "西廊":
                west.append(o)
                self.assertIn("转角", response["caption"])
                self.assertEqual(len(response["angles"]), 2)
                self.assertNotIn("corner", str(response))
                zones = [e["zone"] for e in response["entities"]]
                if "从西" in o["label"]:
                    self.assertEqual(media.name, "from_west.webp")
                    self.assertEqual(zones, [])
                else:
                    self.assertEqual(media.name, "from_east.webp")
                    self.assertEqual(zones, ["east"])
                    self.app.request("GET", frame["layers"][0]["url"], token=self.a)
            if o["group"] == "厨房":
                self.assertEqual(media.name, "top_down.webp")
                self.assertEqual(response["entities"], [])
                kitchen = o
                old = frame["url"]
        self.assertEqual(len(west), 2)
        self.assertEqual(self.facts(), prior)
        for target in ("6_workshop", "15_blue_room", west[0]["handle"]):
            self.fails(404, self.get, path, rev=rev, target=target, angle=kitchen["angle"])
        self.walk("17_library")
        self.assertIsNone(self.slot("viewport-action"))
        self.fails(404, self.get, path, rev=self.state()["rev"],
                   target=kitchen["handle"], angle=kitchen["angle"])
        self.fails(404, self.app.request, "GET", old, token=self.a)


    def test_vials_and_private_masks(self):
        self.start("erin", "roland")
        a, b = self.seats
        self.beat(masks={a: {"lock": "cleared"}})
        self.assertEqual(self.layer_files("south"), ["lock.webp"])
        self.assertEqual(self.layer_files("south", self.b), [])
        self.walk("2_servants_quarters", "9_well", "6_workshop")
        self.beat(step(a, "collect", passes=b))
        state = self.state()
        self.assertIn("rack.webp", self.layer_files("east"))
        labels = {o["label"]: o["count"] for o in state["items"]}
        self.assertNotIn("红色液体", str(self.state(self.b)))
        names = ("钥匙糖浆", "虚空灵液", "脆刃液", "繁花之死")
        slugs = ("key_syrup", "void_ichor", "brittle_blade", "flowering_death")
        for color, cn, count, name, slug in zip(
            ("red", "black", "blue", "purple"), "红黑蓝紫", (3, 1, 2, 1), names, slugs
        ):
            item = self.pack.world["items"]["vial_" + color]
            art = self.pack.assets[item["asset"]]
            self.assertEqual(item["label"], cn + "色液体")
            self.assertEqual(labels[item["label"]], count)
            self.assertEqual(art["alt"], item["label"])
            self.assertEqual(art["path"], f"assets/items/vial_{color}.webp")
            self.assertNotIn(name, str(state))
            self.assertNotIn(slug, str(state))
            self.assertFalse(self.facts()[f"vial.{color}.identified"])
            permits = self.pack.hooks.permits
            self.assertFalse(permits(f"{cn}瓶装的是{name}", {"appendix"}, set()))
            self.assertFalse(permits(f"{color} {slug}", {"appendix"}, set()))
            self.assertTrue(permits(f"{cn}瓶装的是{name}", {f"vial.{color}.identified"}, set()))
        self.beat(step(a, "read", passes=b))
        self.submit()
        self.fails(422, self.publish, decision("蓝瓶装的是脆刃液", to=a))
        self.fails(422, self.publish, decision("蓝瓶装的是脆刃液", effects={
            "extensions": [step(a, "use", color="blue", passes=b)]
        }))
        self.publish(decision("蓝瓶装的是脆刃液", to=a, effects={
            "extensions": [step(a, "use", color="blue", passes=b)]
        }))
        self.assertEqual(self.facts()["vial.blue.remaining"], 1)
        self.assertTrue(self.facts()["vial.blue.identified"])
        self.assertNotIn("脆刃", str(self.state(self.b)))

    def test_memory_policy_paused_and_active(self):
        self.start("erin", "roland", "cecilia")
        a, b, c = self.seats
        state = self.state(self.b)
        opening = state["opening"]
        self.assertEqual(opening["intro"]["text"], self.pack.world["opening"][0]["text"])
        names = ["erin", "roland", "cecilia"]
        ordered = [self.pack.cast[n]["public"]["name"] for _, n in sorted(zip(self.seats, names))]
        self.assertEqual([c["name"] for c in opening["cast"]], ordered)
        self.assertEqual([c["self"] for c in opening["cast"]], [seat == b for seat in sorted(self.seats)])
        self.assertEqual(state["profile"]["name"], self.pack.cast["roland"]["public"]["name"])
        self.assertNotIn("background", str(opening))
        portrait = self.state()["profile"]["portrait"]
        self.assertIn(portrait, str(opening))
        self.submit()
        grant = {a: ["victim.name"]}
        self.fails(422, self.publish, decision("伊泽贝尔", effects=dict(knowledge=grant)))
        self.fails(422, self.publish, decision("她", refs=["victim.name"], effects=dict(knowledge=grant)))
        self.publish(decision("伊泽贝尔", to=a, effects=dict(knowledge=grant)))
        self.assertNotIn("伊泽贝尔", str(self.state(self.b)))
        self.walk("2_servants_quarters", "9_well", "6_workshop")
        self.beat(step(a, "collect", passes=b + "," + c), text="艾琳·维尔站在桌边。")
        self.submit()
        self.publish(decision("她翻开手札。", refs=["erin"]))
        self.assertIn("艾琳", str(self.state(self.b)["journal"]))
        activity = self.i + "members/" + b + "/activity"
        self.post(activity, self.b, status="paused")
        self.submit()
        self.publish(
            line("天色暗了。"),
            decision("一阵恍惚。", effects=dict(extensions=[
                effect("drink", "recognition", seat=a),
                effect("forget", "recognition", subject="mora"),
            ])),
        )
        token = self.tokens[2]
        old = self.state(token)["media"][0]["url"]
        self.app.request("GET", old, token=token)
        self.proceed()
        # The third reader is still on the same cursor. A policy change
        # alone must invalidate the previous grant and narrow their journal.
        self.fails(404, self.app.request, "GET", old, token=token)
        for reader in (self.b, token):
            state = self.state(reader)
            self.assertEqual(state["policyRev"], 1)
            self.assertNotIn("艾琳", str(state))
            self.assertNotIn(portrait, str(state))
            self.assertNotIn("翻开手札", str(state))
            self.assertEqual(state["slots"], [])
        self.assertEqual(self.state()["policyRev"], 0)
        self.assertIn("艾琳", str(self.state()["journal"]))
        self.assertEqual(self.facts()["vial.black.remaining"], 0)
        self.post(activity, self.b, status="active")
        self.proceed(self.b)
        self.proceed(self.b)
        self.proceed(token)
        self.assertIsNotNone(self.slot("entry-transform", self.b))
        self.assertNotIn("艾琳", str(self.state(self.b)))
        with self.db.transaction() as db:
            self.assertIn("艾琳", str([r[0] for r in db.execute("SELECT payload FROM events")]))
        self.submit()
        self.fails(422, self.publish, decision("草药师站在门边。"))
        self.publish(decision("回程", ending="离开庄园。"))
        for reader in (*self.tokens, self.k):
            self.close(reader)
        self.check_exports(self.b, "艾琳")


    def test_timed_work_rest_and_greenhouse(self):
        self.start("thomas")
        a = self.sa
        self.beat(step(a, "cut"), scene="3a_south_lawn", sheets={a: {"hp": -4}})
        self.assertEqual(self.facts()["window"], 1)
        self.assertIn("cut.webp", self.layer_files("north"))
        self.submit()
        self.fails(422, self.publish, decision(effects=dict(scene="5_kitchen")))
        self.fails(422, self.publish, decision(effects={
            "inventory": [dict(seat=a, instance="shears", item="shears", delta=-1)],
            "extensions": [step(a, "cut")],
        }))
        self.publish(decision(effects=dict(extensions=[step(a, "cut")])))
        self.walk("5_kitchen")
        self.assertIn("clear_in.webp", self.layer_files("south"))
        self.submit()
        self.fails(422, self.publish, decision(effects=dict(extensions=[step(a, "rest", safe=True)])))
        self.publish(decision(effects=dict(extensions=[
            effect("light", lamp=True), step(a, "rest", safe=True),
        ])))
        self.assertEqual(self.state()["sheet"]["tracks"][0]["value"], "12 / 12")
        self.walk("6_workshop", "7_greenhouse")
        self.beat(step(a, "rot"), effect("light", lamp=False))
        self.assertIn("幻觉惊恐", self.slot("stage-top-bar")["badges"])
        self.assertEqual(self.facts()["light"], "candle")
        self.beat(step(a, "sun"))
        self.assertEqual(self.facts()["rot"], "dead")
        self.walk("8_western_hall")
        self.assertNotIn("幻觉惊恐", self.slot("stage-top-bar")["badges"])

    def test_theater_and_grave_resolution(self):
        self.start("cecilia")
        a = self.sa
        self.beat(step(a, "necklace"), scene="2_servants_quarters")
        self.walk("9_well", "10_theater")
        self.beat(step(a, "theater"))
        self.assertIn("act1.webp", self.layer_files("west"))
        self.submit()
        self.fails(422, self.publish, decision(effects=dict(scene="9_well")))
        self.publish(decision(effects=dict(extensions=[step(a, "pass")])))
        self.assertIn("act2.webp", self.layer_files("west"))
        self.beat(step(a, "pass"))
        self.assertIn("act3.webp", self.layer_files("west"))
        self.assertIn("shadow.play", self.facts()["known"][a])
        self.walk("9_well")
        self.beat(step(a, "well", hours=3))
        self.walk("18_tomb")
        for layer in ("rocks1", "rocks2", "soil"):
            self.beat(step(a, "stones"))
            self.assertIn(layer + ".webp", self.layer_files("north"))
        self.beat(step(a, "dig"))
        self.assertIn("pit.webp", self.layer_files("north"))
        self.beat(step(a, "rite", name="伊泽贝尔"),
                  effect("deliver", "commissions", hook="ravens", seat=a))
        self.assertFalse(self.facts()["curse"])
        self.assertFalse(self.facts()["sick"])
        self.assertEqual(self.facts()["awards"], {"ravens": 500})
        self.assertFalse(self.facts()["milo"])

    def test_reflection_requires_live_reader_and_current_knowledge(self):
        hooks = self.pack.hooks
        spec = self.pack.capabilities["reflection"]
        facts = dict(self.pack.world["facts"], mirror_healed=True, mirror_network=True)
        ctx = dict(world=self.pack.world, assets=self.pack.assets, scene="13_private_chambers",
                   phase="reading", active=True, atFrontier=True, seat="s", facts=facts,
                   knowledge=["exploration", "mirror.network"], restricted=[])
        option = dict(target="5_kitchen", angle="top_down")
        self.assertTrue(hooks.media_allowed(ctx, "inspection_top_down"))
        self.assertFalse(hooks.media_allowed(ctx, "view_6_west"))
        self.assertFalse(hooks.media_allowed(ctx, "view_15_north"))
        self.assertFalse(hooks.media_allowed(ctx, "layer_shard"))
        for blocked in (
            dict(active=False), dict(atFrontier=False), dict(phase="epilogue"),
            dict(scene="17_library"), dict(knowledge=["exploration"]),
            dict(facts=dict(facts, mirror_healed=False)), dict(facts=dict(facts, mirror_network=False)),
        ):
            denied = dict(ctx, **blocked)
            self.assertFalse(hooks.offer(denied, spec))
            self.assertFalse(hooks.media_allowed(denied, "inspection_top_down"))
            self.fails(404, hooks.read, denied, spec, option)
        for target in ("6_workshop", "15_blue_room"):
            self.fails(404, hooks.read, ctx, spec, dict(target=target, angle="normal"))

