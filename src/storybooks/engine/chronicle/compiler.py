"""Personal editions are staged by digest, then granted in one transaction."""

import json
import os

from ...platform.assets import verified
from ...platform.ports import Error, check, dump, now, sha, uid
from .. import projection
from ..context import Context
from ..contracts import EditionManifest
from . import export_html, export_json, export_pptx

FORMATS = {
    "json": (export_json, "application/json"),
    "html": (export_html, "text/html"),
    "pptx": (
        export_pptx,
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ),
}


def frozen(x):
    row = x.row
    seats = x.sql("""SELECT id,principal_id,signature_json,closed_at,status FROM members
        WHERE instance_id=:i AND agent_id IS NULL AND status!='left' ORDER BY id""").fetchall()
    return sha(
        [
            x.pack.pins,
            row["frontier"],
            row["sign_until"],
            [tuple(s) for s in seats],
            x.one("SELECT max(seq) FROM events WHERE instance_id=:i")[0],
        ]
    ), seats


def shared_lines(x):
    """The human Keeper keeps shared narration, never a collection of whispers."""
    players = x.players()
    for event in x.sql(
        "SELECT beat,payload,created FROM events WHERE instance_id=:i AND beat IS NOT NULL ORDER BY seq"
    ):
        if "to" in json.loads(event["payload"]):
            continue
        visible = []
        for sid in players:
            data = x.one(
                "SELECT data FROM snapshots WHERE instance_id=:i AND beat=:b AND seat=:s",
                b=event["beat"],
                s=sid,
            )
            entry = projection.narrow(x, sid, json.loads(data[0])).data.get("entry")
            if not entry:
                break
            visible.append(entry)
        if (
            visible
            and len(visible) == len(players)
            and all(e == visible[0] for e in visible)
        ):
            yield dict(visible[0], created=event["created"], origin="live")


def compile_book(x, seat, key, seats):
    row = x.row
    m = x.pack.manifest
    if seat in x.players():
        entries = list(reversed(list(projection.journal(x, seat, 2**62))))
    else:
        entries = list(shared_lines(x))
    for n, e in enumerate(entries, 1):
        e["id"] = f"e{n}"
    signatures = [
        json.loads(s["signature_json"])
        for s in seats
        if s["signature_json"] and s["signature_json"] != "{}"
    ]
    content = dict(
        format="storybooks.edition/1",
        editionId=key,
        title=m["title"],
        perspective="personal",
        chapters=[dict(number=1, title="第一章", first="e1" if entries else None)],
        entries=entries,
        frames=[],
        media=[],
        colophon=dict(
            durationSeconds=row["ended_at"] - row["started_at"],
            signatures=[s for s in signatures if projection.allowed(x, seat, s)],
        ),
        credits=x.pack.attribution,
    )
    credits = m["credits"]
    allow = (
        m.get("allowDownload", False) is True
        and credits.get("allowDownload", True) is True
        and bool(credits.get("license"))
        and credits.get("distribution", "private") in ("personal", "public")
    )
    return EditionManifest(key, content, allow)


class Archive:
    def __init__(self, db, catalog, settings):
        self.db = db
        self.catalog = catalog
        self.root = settings.data_dir / "editions"
        self.key = settings.asset_key

    def store(self, data):
        self.root.mkdir(parents=True, exist_ok=True)
        digest = sha(data)
        tmp = self.root / uid()
        with tmp.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(self.root / digest)
        fd = os.open(self.root, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        return digest

    def finalize(self, iid):
        return self.seal(iid, now())

    def seal_due(self, at=None):
        at = now() if at is None else at
        with self.db.transaction() as c:
            ids = [
                r[0]
                for r in c.execute(
                    """SELECT id FROM book_instances i WHERE phase='epilogue' AND
                (sign_until<=? OR NOT EXISTS (SELECT 1 FROM members m WHERE m.instance_id=i.id
                AND status='active' AND agent_id IS NULL AND closed_at IS NULL))""",
                    (at,),
                )
            ]
        sealed = 0
        failure = None
        for i in ids:
            try:
                sealed += self.seal(i, at)
            except (Error, OSError) as exc:
                failure = exc
        if failure:
            raise failure
        return sealed

    def seal(self, iid, at):
        with self.db.writer() as c:
            row = c.execute(
                "SELECT * FROM book_instances WHERE id=? AND phase='epilogue'", (iid,)
            ).fetchone()
            if not row:
                return 0
            pack = self.catalog.resolve(row)
            x = Context(c, iid, pack, self.key)
            pin, seats = frozen(x)
            if at < row["sign_until"] and any(
                not s["closed_at"] and s["status"] == "active" for s in seats
            ):
                return 0
            jobs = []
            for s in seats:
                audience = "seat/" + s["id"]
                x.sql(
                    "INSERT OR IGNORE INTO seal_jobs VALUES(:i,:a,:k,:h,'staging')",
                    a=audience,
                    k=uid(),
                    h=pin,
                )
                job = x.one(
                    "SELECT * FROM seal_jobs WHERE instance_id=:i AND audience_key=:a",
                    a=audience,
                )
                check(job["frozen"] == pin, 409, "changed")
                jobs.append((s, job))
        staged = []
        for s, job in jobs:
            with self.db.transaction() as c:
                x = Context(c, iid, pack, self.key)
                manifest = compile_book(x, s["id"], job["id"], seats)
                policy = sha(sorted(projection.restricted(x, s["id"])))
                seq = x.one("SELECT max(seq) FROM events WHERE instance_id=:i")[0]
            digest = self.store(dump(vars(manifest)).encode())
            staged.append((s, job, policy, digest))
        with self.db.writer() as c:
            x = Context(c, iid, pack, self.key)
            if x.row["phase"] != "epilogue":
                return 0
            check(frozen(x)[0] == pin, 409, "changed")
            for s, j, policy, digest in staged:
                x.sql(
                    "INSERT INTO bound_editions VALUES(:k,:i,:a,:s,:n,:p,1,:h,:h,:ts)",
                    k=j["id"],
                    a=j["audience_key"],
                    s=s["id"],
                    n=seq,
                    p=policy,
                    h=digest,
                    ts=at,
                )
                x.sql(
                    "INSERT INTO edition_grants VALUES(:k,:p,:ts,NULL)",
                    k=j["id"],
                    p=s["principal_id"],
                    ts=at,
                )
            x.sql("UPDATE seal_jobs SET status='done' WHERE instance_id=:i")
            x.sql("DELETE FROM media_grants WHERE instance_id=:i")
            x.sql(
                "UPDATE book_instances SET phase='bound',rev=rev+1,sealed_at=:ts WHERE id=:i",
                ts=at,
            )
            return 1

    def shelf(self, c, principal):
        return [
            dict(r)
            for r in c.execute(
                """SELECT e.id,e.created_at,i.book_id FROM edition_grants g
            JOIN bound_editions e ON e.id=g.edition_id JOIN book_instances i ON i.id=e.instance_id
            WHERE g.principal_id=? AND g.revoked_at IS NULL""",
                (principal,),
            )
        ]

    def read(self, c, principal, key, download=False):
        row = c.execute(
            """SELECT manifest_sha256 FROM bound_editions e JOIN edition_grants g ON g.edition_id=e.id
            WHERE e.id=? AND principal_id=? AND revoked_at IS NULL""",
            (key, principal),
        ).fetchone()
        if not row:
            raise Error()
        data = (self.root / row[0]).read_bytes()
        check(sha(data) == row[0], 500, "archive_integrity")
        doc = json.loads(data)
        check(not download or doc["allow_download"], 403, "download_disabled")
        return doc

    def archive(self, principal, method, path, b):
        if (
            method == "POST"
            and len(path) == 3
            and path[0] == "editions"
            and path[2] == "bookmark"
        ):
            with self.db.writer() as c:
                doc = self.read(c, principal, path[1])
                page = b["page"]
                check(type(page) is int and 0 <= page <= len(doc["content"]["entries"]))
                c.execute(
                    "INSERT OR REPLACE INTO book_bookmarks VALUES(?,?,?)",
                    (path[1], principal, page),
                )
                return dict(page=page)
        with self.db.transaction() as c:
            if path == ["editions"] and method == "GET":
                return dict(editions=self.shelf(c, principal))
            if path[0] == "exports" and method == "GET":
                job = c.execute(
                    "SELECT * FROM artifacts WHERE id=?", (path[1],)
                ).fetchone()
                if not job:
                    raise Error()
                self.read(c, principal, job["edition_id"], True)
                if len(path) == 2:
                    return dict(job)
                if path[2:] != ["file"]:
                    raise Error()
                file = self.root / job["hash"]
                check(sha(file.read_bytes()) == job["hash"], 500, "archive_integrity")
                return file, FORMATS[job["format"]][1]
            if path[0] != "editions":
                raise Error()
            key = path[1]
            doc = self.read(c, principal, key, method == "POST")
            content = doc["content"]
            if method == "GET":
                if len(path) == 4 and path[2] == "frames":
                    # Imported stills are scoped to this granted manifest. Never
                    # resolve a caller-supplied filesystem path or a live scene.
                    for frame in content.get("frames", ()):
                        if str(frame["id"]) == path[3] and frame["mime"] == "image/png":
                            return verified(self.root, dict(
                                path=frame["ref"], sha256=frame["sha256"], mime=frame["mime"]
                            ))
                    raise Error()
                if path[2:] == ["pages"]:
                    start = max(0, int(b.get("after", 0)))
                    return dict(entries=content["entries"][start : start + 50])
                if path[2:] == ["bookmark"]:
                    saved = c.execute(
                        "SELECT page FROM book_bookmarks WHERE edition_id=? AND principal=?",
                        (key, principal),
                    ).fetchone()
                    return dict(page=saved[0] if saved else 0)
                if len(path) != 2:
                    raise Error()
                return dict(content, allowDownload=doc["allow_download"])
            if path[2:] != ["exports"] or method != "POST":
                raise Error()
            fmt = b["format"]
            check(fmt in FORMATS)
            old = c.execute(
                "SELECT id FROM artifacts WHERE edition_id=? AND format=?", (key, fmt)
            ).fetchone()
            if old:
                return dict(jobId=old[0])
        data = FORMATS[fmt][0].render(content)
        digest = self.store(data)
        with self.db.writer() as c:
            self.read(c, principal, key, True)
            c.execute(
                "INSERT OR IGNORE INTO artifacts VALUES(?,?,?,'ready',?,?)",
                (key, fmt, uid(), digest, len(data)),
            )
            return dict(
                jobId=c.execute(
                    "SELECT id FROM artifacts WHERE edition_id=? AND format=?",
                    (key, fmt),
                ).fetchone()[0]
            )
