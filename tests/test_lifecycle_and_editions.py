import json
import shutil
import sqlite3
import zipfile
from dataclasses import replace
from unittest.mock import patch
from xml.etree import ElementTree as ET

from support import FIXTURES, Game, decision, line, make_app

from storybooks.engine.catalog import Catalog
from storybooks.platform.ports import Error
from storybooks.rulesets.registry import discover


class Lifecycle(Game):
    def test_empty_and_catalog(self):
        app = make_app(replace(self.settings, book_dirs=()))
        self.assertEqual(app.request("GET", "/api/v1/desk")["books"], [])
        self.assertTrue(app.request("GET", "/api/health")["ok"])
        pack = self.app.service.build("freeform-book")
        self.assertEqual(
            pack.pins, Catalog([FIXTURES], discover()).build("freeform-book").pins
        )
        with self.assertRaises(TypeError):
            pack.world["facts"]["echoed"] = True
        with self.assertRaises(Error):
            self.app.service.resolve(dict(pack.pins, book_digest="wrong"))
        with self.assertRaises(Error):
            Catalog([FIXTURES, FIXTURES], discover())

    def test_back_replace_and_hidden_data(self):
        self.assertNotIn("白羽", str(self.get("desk")))
        self.setup_table()
        self.assertNotIn("白羽", str(self.get(self.i + "cast")))
        self.fails(422, self.post, self.i + "characters", mode="custom")
        self.fails(409, self.transition, "start")
        self.claim(self.a, self.sa, "pen")
        self.assertNotIn("白羽", str(self.state()))
        self.transition("back")
        self.transition("back")
        self.assertEqual(self.state()["phase"], "cover")
        new = self.post(
            self.t + "/replace-book",
            bookId="freeform-book",
            rev=self.get(self.t)["rev"],
        )
        self.assertEqual(new["generation"], 2)
        self.fails(404, self.state)

    def finish(self):
        self.setup_table(preset=True)
        self.launch()
        self.submit()
        self.publish(
            line("白羽"),
            line("正文 < & >  ", effects={"forget": {self.sa: ["bird"]}}),
            decision(ending="全书终"),
        )
        self.proceed()
        self.proceed()

    def test_binding_and_reset(self):
        self.finish()
        self.assertEqual(self.state()["phase"], "epilogue")
        self.fails(409, self.post, self.t + "/reset", rev=self.get(self.t)["rev"])
        self.fails(422, self.close, stampId="unknown")
        self.close(signature="作者", stampId="star")
        self.close(self.k)
        self.assertEqual(self.state()["phase"], "bound")
        edition = self.get("editions")["editions"][0]["id"]
        path = "editions/" + edition
        original = self.get(path)
        self.post(path + "/bookmark", page=1)
        self.assertEqual(self.get(path + "/bookmark")["page"], 1)
        self.assertIn("作者", str(original))
        self.assertNotIn("白羽", str(original))
        self.fails(404, self.get, path, self.b)
        self.fails(
            403, self.post, self.t + "/reset", self.k, rev=self.get(self.t)["rev"]
        )
        room = self.post(self.t + "/reset", rev=self.get(self.t)["rev"])
        self.assertEqual((room["generation"], room["phase"]), (2, "cover"))
        self.assertEqual(original, self.get(path))
        with self.db.writer() as c:
            self.assertEqual(c.execute("PRAGMA foreign_key_check").fetchall(), [])
            for sql in (
                "DELETE FROM bound_editions",
                "UPDATE bound_editions SET source_seq=9",
                "UPDATE book_instances SET rev=55 WHERE phase='bound'",
            ):
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)

    def test_deadline_retry_and_exports(self):
        self.finish()
        with self.db.transaction() as c:
            end, until = c.execute(
                "SELECT ended_at,sign_until FROM book_instances"
            ).fetchone()
        self.assertEqual(until - end, 86400)
        seal = self.app.service.seal_due
        self.assertEqual(seal(until - 1), 0)
        with patch.object(self.app.service, "store", side_effect=OSError):
            with self.assertRaises(OSError):
                seal(until)
        self.assertEqual(self.get("editions")["editions"], [])
        self.assertEqual(seal(until), 1)
        self.assertEqual(seal(until), 0)
        path = "editions/" + self.get("editions")["editions"][0]["id"]
        for fmt in ("json", "html", "pptx"):
            job = self.post(path + "/exports", format=fmt)["jobId"]
            self.assertEqual(job, self.post(path + "/exports", format=fmt)["jobId"])
            self.fails(404, self.get, "exports/" + job + "/file", self.b)
            file, _ = self.get("exports/" + job + "/file")
            data = file.read_bytes()
            if fmt == "json":
                self.assertIn("正文 < & >  ", str(json.loads(data)))
            if fmt == "html":
                self.assertIn(b"&lt; &amp; &gt;", data)
            if fmt == "pptx":
                with zipfile.ZipFile(file) as z:
                    self.assertIsNone(z.testzip())
                    self.assertIn("ppt/presentation.xml", z.namelist())
                    data = b""
                    for name in z.namelist():
                        raw = z.read(name)
                        data += raw
                        doc = ET.fromstring(raw)
                        for tag, attr in [("Relationship", "Id"), ("cNvPr", "id")]:
                            ids = [
                                e.attrib[attr]
                                for e in doc.iter()
                                if e.tag.endswith("}" + tag)
                            ]
                            self.assertEqual(len(ids), len(set(ids)))
            self.assertNotIn("白羽".encode(), data)
            self.assertIn(b"Fixture authors", data)

    def test_distribution(self):
        folder = self.root / "books"
        shutil.copytree(FIXTURES, folder)
        path = folder / "freeform-book/book.json"
        m = json.loads(path.read_text())
        m["allowDownload"] = False
        path.write_text(json.dumps(m))
        self.app.service.catalog = Catalog([folder], discover())
        self.finish()
        self.close()
        self.close(self.k)
        path = "editions/" + self.get("editions")["editions"][0]["id"]
        self.assertFalse(self.get(path)["allowDownload"])
        for fmt in ("json", "html", "pptx"):
            self.fails(403, self.post, path + "/exports", format=fmt)

    def test_keeper_shared_chronicle(self):
        self.setup_table()
        self.launch()
        self.submit()
        self.publish(
            line("只给甲", to=self.sa), decision("大家都能看到", ending="合书")
        )
        self.proceed()
        self.close()
        self.close(self.k)
        key = self.get("editions", self.k)["editions"][0]["id"]
        doc = self.get("editions/" + key, self.k)
        self.assertIn("大家都能看到", str(doc))
        self.assertNotIn("只给甲", str(doc))

    def test_recovery_and_bookmark_independence(self):
        session = self.app.request("POST", "/api/v1/sessions", dict(remember=True))
        self.a = session["token"]
        self.setup_table()
        self.launch()
        self.submit()
        self.publish(decision(ending="完成"))
        self.close()
        self.close(self.k)
        self.fails(
            401, self.app.request, "POST", "/api/v1/sessions", dict(recovery=self.code)
        )
        new = self.app.request(
            "POST", "/api/v1/sessions", dict(recovery=session["recovery"])
        )
        self.assertNotEqual(self.a, new["token"])
        self.assertEqual(self.get("editions"), self.get("editions", new["token"]))

    def test_asset_integrity_and_probes(self):
        from storybooks.platform.assets import safe, verified
        from storybooks.platform.ports import sha

        p = self.root / "proof.txt"
        p.write_bytes(b"unchanged")
        item = dict(path=p.name, sha256=sha(p.read_bytes()), mime="text/plain")
        self.assertEqual(verified(self.root, item)[0], p.resolve())
        p.write_bytes(b"changed")
        self.fails(404, verified, self.root, item)
        (self.root / "link").symlink_to(p.resolve())
        for path in ("link", "../README.md", "/etc/passwd"):
            self.fails(404, safe, self.root, path)
        for _ in range(self.settings.max_room_probes_per_min):
            self.fails(404, self.get, "tables/VOID")
        self.fails(429, self.get, "tables/VOID")

    def test_preset_only_and_table_crud(self):
        self.setup_table()
        path = "/api/v1/" + self.t
        b = {"generation": 1, "requestId": "rename", "title": "新标题"}
        self.app.request("PATCH", path, b, self.a, self.get(self.t)["rev"])
        self.assertEqual(self.get(self.t)["title"], "新标题")
        self.app.request(
            "DELETE", path, dict(b, requestId="close"), self.a, self.get(self.t)["rev"]
        )
        self.fails(404, self.get, self.t)
        self.app.settings = replace(self.settings, preset_only=True)
        self.fails(
            403,
            self.post,
            "tables",
            bookId="freeform-book",
            title="桌",
            displayName="乙",
        )
        self.assertEqual(self.get("desk")["tables"], [])

    def test_preset_host_pregame_replace_vs_operator_reset(self):
        from storybooks.platform import presets

        self.app.settings = replace(self.settings, preset_only=True)
        presets.bootstrap(
            self.db,
            self.app.service,
            [
                dict(
                    code="PRESET99",
                    title="测试预设桌",
                    bookId="freeform-book",
                    allowedBooks=["freeform-book"],
                )
            ],
        )
        card = self.get("tables/PRESET99")
        self.post(
            "tables/PRESET99/join",
            self.a,
            generation=card["generation"],
            displayName="甲",
            role="player",
        )
        # Host may switch books pregame within the preset allowlist
        switched = self.post(
            "tables/PRESET99/replace-book",
            self.a,
            self.get("tables/PRESET99")["rev"],
            generation=card["generation"],
            bookId="freeform-book",
        )
        self.assertEqual(switched["generation"], card["generation"] + 1)
        # Rejoin as host and confirm reset still requires operator in preset mode
        self.post(
            "tables/PRESET99/join",
            self.a,
            generation=switched["generation"],
            displayName="甲",
            role="player",
        )
        self.fails(
            403,
            self.post,
            "tables/PRESET99/reset",
            self.a,
            self.get("tables/PRESET99")["rev"],
            generation=switched["generation"],
            bookId="freeform-book",
        )
