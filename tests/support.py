import tempfile
import unittest
from pathlib import Path

from storybooks.__main__ import Settings, make_app
from storybooks.platform import presets
from storybooks.platform.ports import Error, uid

FIXTURES = Path(__file__).parent / "fixtures"


class Game(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.settings = Settings(
            db=self.root / "test.sqlite",
            data_dir=self.root,
            book_dirs=(FIXTURES,),
            port=0,
        )
        self.app = make_app(self.settings)
        self.db = self.app.db
        self.a, self.b, self.k = [self.session() for _ in range(3)]
        self.g = 1

    def session(self):
        return self.app.request("POST", "/api/v1/sessions", {"remember": True})["token"]

    def get(self, path, token=None, **data):
        return self.app.request("GET", "/api/v1/" + path, data, token or self.a)

    def post(self, path, token=None, rev=None, **b):
        b.setdefault("requestId", uid())
        b.setdefault("generation", self.g)
        return self.app.request("POST", "/api/v1/" + path, b, token or self.a, rev)

    def setup_table(self, two=False, agent=False, preset=False):
        if preset:
            presets.bootstrap(
                self.db,
                self.app.service,
                [dict(code="T01", bookId="freeform-book", title="测试")],
            )
            with self.db.writer() as c:
                c.execute("UPDATE principals SET operator=1 WHERE rowid=1")
            room = self.get("tables/T01")
            self.sa = self.post("tables/T01/join", displayName="甲")["seat"]
        else:
            room = self.post(
                "tables", bookId="freeform-book", title="测试", displayName="甲"
            )
            self.sa = room["seat"]
        self.code = room["code"]
        self.t = "tables/" + self.code
        self.iid = room["instanceId"]
        self.i = "instances/" + self.iid + "/"
        self.two = two
        if two:
            self.sb = self.post(self.t + "/join", self.b, displayName="乙")["seat"]
        if not agent:
            self.sk = self.post(
                self.t + "/join", self.k, displayName="主持", role="keeper"
            )["seat"]
        self.transition("open")
        self.transition("cast")

    def transition(self, op):
        return self.post(self.i + "transitions", rev=self.get(self.t)["rev"], op=op)

    def claim(self, token, seat, template):
        draft = self.post(
            self.i + "characters", token, mode="pregen", templateId=template
        )
        path = self.i + "characters/" + draft["id"]
        v = self.post(path + "/validate", token, 1)
        self.post(path + "/lock", token, 2, validationDigest=v["validationDigest"])
        self.post(self.i + "members/" + seat + "/ready", token, ready=True)

    def launch(self, agent=False):
        self.claim(self.a, self.sa, "pen")
        if self.two:
            self.claim(self.b, self.sb, "paper")
        if not agent:
            self.post(self.i + "members/" + self.sk + "/ready", self.k, ready=True)
        self.transition("start")

    def state(self, token=None):
        return self.get(self.i + "state", token)

    def submit(self, token=None, **extra):
        return self.post(
            self.i + "intents",
            token,
            baseWorldVersion=self.state(token)["worldVersion"],
            detail="写字",
            **extra,
        )

    def fence(self):
        inbox = self.get(self.i + "keeper/inbox", self.k)
        ids = [p["id"] for p in inbox["pending_commands"]]
        return dict(cmd_id=ids[0], extra_cmd_ids=ids[1:], epoch=inbox["epoch"])

    def publish(self, *beats, **extra):
        return self.post(
            self.i + "keeper/publish",
            self.k,
            beats=list(beats),
            **self.fence(),
            **extra,
        )

    def proceed(self, token=None, op="continue", **extra):
        return self.post(
            self.i + "receipts",
            token,
            beatId=self.state(token)["beatId"],
            op=op,
            **extra,
        )

    def close(self, token=None, **extra):
        return self.post(self.i + "epilogue/close", token, **extra)

    def fails(self, status, fn, *args, **kwargs):
        with self.assertRaises(Error) as cm:
            fn(*args, **kwargs)
        self.assertEqual(cm.exception.status, status, cm.exception.body)


def line(text="一行字", **kw):
    return dict(type="narration", text=text, **kw)


def decision(text="继续", **kw):
    return dict(type="decision", text=text, **kw)
