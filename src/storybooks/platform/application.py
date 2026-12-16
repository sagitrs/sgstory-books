import json

from . import auth, long_poll, tables
from .ports import Error, Services, check, dump, plain, sha
from .sse import Probes


class Application:
    def __init__(self, settings, db, service: Services):
        self.settings = settings
        self.db = db
        self.service = service
        self.probes = Probes(settings.max_room_probes_per_min)

    def table(self, c, p, i, path, b, rev, method):
        principal = p["id"]
        if method != "POST":
            check(not path and method in ("PATCH", "DELETE"), 404, "not_found")
            check(rev == i["table_rev"], 409, "revision")
            if not p["operator"]:
                check(
                    i["mode"] == "open" and tables.member(c, i, principal)["host"],
                    403,
                    "host_required",
                )
            if method == "PATCH":
                c.execute(
                    "UPDATE tables SET title=? WHERE id=?",
                    (plain(b["title"]), i["table_id"]),
                )
                return dict(title=b["title"])
            check(i["phase"] in (*tables.PREGAME, "bound"), 409, "unfinished")
            tables.retire(c, i)
            c.execute("UPDATE tables SET status='closed' WHERE id=?", (i["table_id"],))
            return dict(closed=True)
        if path == ["join"]:
            limit = self.service.capacity(i)
            return tables.join(c, i, principal, b, limit)
        check(rev == i["table_rev"], 409, "revision", rev=i["table_rev"])
        if not p["operator"]:
            check(tables.member(c, i, principal)["host"], 403, "host_required")
        if path in (["reset"], ["replace-book"]):
            pregame_switch = path[0] == "replace-book"
            if pregame_switch:
                check(i["phase"] in tables.PREGAME, 409, "started")
            pins, _ = self.service.selection(b.get("bookId", i["book_id"]))
            return tables.card(
                tables.replace(
                    c,
                    i,
                    pins,
                    p["operator"],
                    b.get("abandon") is True,
                    pregame_switch=pregame_switch,
                )
            )
        if path == ["keeper-invitations"]:
            return long_poll.invite(c, i, b, settings=self.settings)
        if len(path) == 3 and path[0] == "keeper-invitations" and path[2] == "cancel":
            return long_poll.invite(c, i, b, path[1], settings=self.settings)
        raise Error()

    def create(self, c, principal, b):
        check(not self.settings.preset_only, 403, "preset_only")
        rid = plain(b["requestId"])
        old = c.execute(
            "SELECT hash,result FROM creations WHERE principal=? AND request_id=?",
            (principal, rid),
        ).fetchone()
        if old:
            check(old[0] == sha(b), 409, "idempotency_conflict")
            return json.loads(old[1])
        pins, limit = self.service.selection(b["bookId"])
        i = tables.create(c, b["title"], pins)
        result = dict(
            tables.card(i),
            **tables.join(c, i, principal, b, limit),
        )
        c.execute(
            "INSERT INTO creations VALUES(?,?,?,?)",
            (principal, rid, sha(b), dump(result)),
        )
        return result

    def request(self, method, path, b=None, token="", rev=None, ip="local", seat=None):
        b = b or {}
        parts = path.strip("/").split("/")
        if parts == ["api", "health"] and method == "GET":
            return dict(ok=True, version="2.0.0")
        if parts[:2] == ["api", "agent"]:
            return long_poll.route(
                self.db, self.settings, self.service, token, method, parts[2:], b
            )
        if parts[:2] != ["api", "v1"]:
            raise Error()
        path = parts[2:]
        write = method != "GET"
        if path == ["sessions"] and method == "POST":
            with self.db.writer() as c:
                return auth.guest(c, b.get("recovery"), b.get("remember") is True)
        if not write and path == ["desk"]:
            with self.db.transaction() as c:
                shelf = (
                    self.service.shelf(c, auth.session(c, token)["id"]) if token else []
                )
                rooms = (
                    []
                    if self.settings.preset_only
                    else [
                        dict(r)
                        for r in c.execute(
                            "SELECT code,title FROM tables WHERE mode='open' AND status='open'"
                        )
                    ]
                )
            return dict(
                books=[] if self.settings.preset_only else self.service.books(),
                tables=rooms,
                editions=shelf,
                presetOnly=self.settings.preset_only,
            )
        if (
            not write
            and len(path) == 3
            and path[0] == "books"
            and path[2] == "synopsis"
        ):
            for book in self.service.books():
                if book["id"] == path[1]:
                    return book
            raise Error()
        if not write and path[0] == "public":
            return self.service.public(path[1])
        if path[0] in ("editions", "exports"):
            with self.db.transaction() as c:
                principal = auth.session(c, token)["id"]
            return self.service.archive(principal, method, path, b)
        if not write and path[0] == "tables" and len(path) == 2:
            with self.db.transaction() as c:
                try:
                    i = tables.current(c, code=path[1])
                    card = tables.card(i)
                    if token:
                        principal = auth.session(c, token)["id"]
                        card["joined"] = bool(c.execute(
                            "SELECT 1 FROM members WHERE instance_id=? AND principal_id=? "
                            "AND agent_id IS NULL AND status!='left'", (i["id"], principal)
                        ).fetchone())
                        card["keeperAvailable"] = not c.execute(
                            "SELECT 1 FROM members WHERE instance_id=? AND role='keeper' AND status!='left' "
                            "UNION ALL SELECT 1 FROM keeper_invites WHERE instance_id=? AND status='pending'",
                            (i["id"], i["id"]),
                        ).fetchone()
                    return card
                except Error:
                    self.probes.charge(ip)
                    raise
        # Both snapshot and inspector reads issue short-lived media grants.
        # Reserve the writer before reading to avoid a concurrent SQLite upgrade.
        grants = path[-1] in ("state", "read")
        with self.db.transaction(write or grants, notify=write) as c:
            p = auth.session(c, token)
            principal = p["id"]
            if path == ["tables"] and method == "POST":
                return self.create(c, principal, b)
            if not write and path[0] == "media":
                g = auth.media(c, self.settings.asset_key, principal, path[1])
                i = tables.current(c, iid=g["instance_id"])
                tables.member(c, i, principal, g["seat"])
                return self.service.media(c, i, g)
            if path[0] == "tables" and write:
                i = tables.current(c, code=path[1])
                sid = ""

                def call():
                    return self.table(c, p, i, path[2:], b, rev, method)
            elif path[0] == "instances":
                i = tables.current(c, iid=path[1])
                m = tables.member(c, i, principal, seat)
                sid = m["id"]

                def call():
                    result = self.service.instance(
                        c, i, m, sha(token), method, path[2:], b, rev
                    )
                    if not write and path[2:] == ["state"]:
                        result["tableRev"] = i["table_rev"]
                        result["aiKeeperConfigured"] = bool(
                            self.settings.default_keeper_account
                            and self.settings.default_keeper_agent
                        )
                        result["canReplace"] = bool(
                            m["host"]
                            and (
                                i["mode"] == "open"
                                or i["phase"] in tables.PREGAME
                                or p["operator"]
                            )
                        )
                        if result["canReplace"] and i["phase"] in tables.PREGAME:
                            allowed = c.execute(
                                "SELECT allowed FROM presets WHERE table_id=?", (i["table_id"],)
                            ).fetchone()
                            result["volumes"] = [
                                dict(id=v["id"], title=v["title"]) for v in self.service.books()
                                if not allowed or v["id"] in json.loads(allowed[0])
                            ]
                    return result
            else:
                raise Error()
            if not write:
                return call()
            check(
                b.get("generation", b.get("expectedGeneration")) == i["generation"],
                409,
                "generation",
            )

            def execute():
                result = call()
                if "instanceId" not in result:
                    tables.bump(c, i)
                    result.setdefault("rev", i["table_rev"] + 1)
                return result

            result = long_poll.once(c, i, principal, sid, [method, *path], b, execute)
        if path[-2:] == ["epilogue", "close"]:
            self.service.finalize(i["id"])
        return result
