"""Reconcile a completed, single-reader rehearsal into a private v1 edition.

Run offline with --rehearsal FILE --session-log FILE --frames FILE --db FILE
--data-dir DIR and --principal ID of the existing reader. For an empty database
omit --principal to provision a new reader and receive its recovery key.
Keep that output private. No live table or legacy account is imported.
"""

import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import tempfile
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "f85a71ff1d5eda075f1a023bf5aa1bdd731554ec493fb05600f68aa01bb0b202"
TABLES = (("commands", "commands", 42), ("journal", "journal", 261),
          ("story_beats", "beats", 155))


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True,
                      allow_nan=False)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def uid():
    return secrets.token_hex(16)


def timestamp(value):
    return int(datetime.fromisoformat(value).timestamp())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stage(directory, data):
    digest = sha(data)
    path = directory / digest
    if not path.exists():
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    return digest


def reconcile(c, log, staging, index):
    require(c.execute("SELECT sha256 FROM archive_source").fetchall() == [(SOURCE,)],
            "unexpected source digest")
    for table, key, count in TABLES:
        rows = log[key]
        require(len(rows) == count, f"unexpected {key} count")
        query = c.execute(f"SELECT * FROM {table} ORDER BY id")
        fields = [col[0] for col in query.description]
        for actual, expected in zip(query, rows, strict=True):
            require(actual == tuple(expected[k] for k in fields),
                    f"{key} mismatch at {expected['id']}")
    require(all(b["status"] == "released" for b in log["beats"]), "unreleased beats")
    [(legacy,)] = c.execute("SELECT seat_id FROM seats WHERE status='active'")
    require(all(row["payload"].get("seat_id", legacy) == legacy for row in log["commands"]),
            "multiple audiences")
    snapshots = c.execute(
        """SELECT s.beat_id, s.journal_max, s.projection, v.provenance, v.scene
           FROM story_snapshots s JOIN visual_events v USING(beat_id)
           WHERE s.seat_id=? ORDER BY s.beat_id""", (legacy,)
    )
    frames = []
    previous = 0
    for raw, beat, snap in zip(json.loads(index.read_bytes()), log["beats"], snapshots,
                               strict=True):
        bid, ceiling, projection, provenance, scene = snap
        view = json.loads(projection)
        require(raw["id"] == beat["id"] == bid and raw["journalMax"] == ceiling
                and previous < ceiling <= log["journal"][-1]["id"]
                and raw["provenance"] == provenance and raw["scene"] == scene
                and raw["beat"] == view["beat"] and raw["dir"] == view["facing"]
                and raw["location"] == view["scene_name"] and raw["time"] == view["game_time"]
                and raw["round"] == view["round"], f"snapshot mismatch at {bid}")
        previous = ceiling
        filename = raw["file"]
        path = index.parent / filename
        require(path.name == filename and not path.is_symlink() and path.is_file(),
                "invalid frame path")
        data = path.read_bytes()
        require(data.startswith(b"\x89PNG\r\n\x1a\n") and sha(data) == raw["sha256"],
                f"frame digest mismatch at {bid}")
        # Check every source file, including byte-identical consecutive frames.
        ref = stage(staging, data)
        frames.append(dict(id=bid, sha256=ref, ref=ref, mime="image/png",
                           provenance="reconstructed", sourceProvenance=provenance,
                           journalMax=ceiling, dir=raw["dir"], scene=scene,
                           location=raw["location"], time=raw["time"], round=raw["round"],
                           caption=raw["beat"]["text"], beat=raw["beat"]))
    require(previous == log["journal"][-1]["id"], "incomplete frame coverage")
    receipts = [dict(storyId=story, beatId=bid, readAt=at) for story, bid, at in
                c.execute("SELECT story_id,beat_id,read_at FROM story_receipts ORDER BY story_id")]
    require(receipts[-1]["beatId"] == frames[-1]["id"], "unread ending")
    return legacy, frames, receipts


def book_metadata(directory, title):
    # An archived instance has no executable hooks or live catalog dependency.
    candidates = ([directory / "book.json"] if directory is not None
                  else (ROOT / "books.local").glob("*/book.json"))
    [manifest] = [path for path in candidates if json.loads(path.read_bytes())["title"] == title]
    book = json.loads(manifest.read_bytes())
    credit = manifest.parent / book["credits"]["attribution"]
    require(credit.resolve().is_relative_to(manifest.parent.resolve()), "invalid attribution")
    return book, credit.read_text(encoding="utf8")


def transcript(journal, frames):
    entries = []
    current = iter(frames)
    frame = next(current)
    for row in journal:
        while frame["journalMax"] < row["id"]:
            frame = next(current)
        item = dict(id=f"e{row['id']}", sourceId=row["id"], kind=row["entry_type"],
                    speaker=row["label"], text=row["text"], round=row["round"],
                    created=timestamp(row["created_at"]), origin="legacy",
                    frameId=frame["id"], scene=frame["location"])
        if item["kind"] == "dice":
            # Source-only metadata. Missing faces remain absent.
            item["dice"] = row["meta"]
        entries.append(item)
    return entries


def store_rows(c, iid, seat, log, frames):
    for row in log["commands"]:
        c.execute("INSERT INTO commands VALUES(?,?,?,?,?,?,?)",
                  (iid, str(row["id"]), seat, row["kind"], encode(row), row["status"],
                   timestamp(row["created_at"])))
    for pos, (beat, frame) in enumerate(zip(log["beats"], frames, strict=True), 1):
        bid = str(beat["id"])
        c.execute("INSERT INTO beats VALUES(?,?,?,'released',?)", (iid, bid, pos, encode(beat)))
        c.execute("INSERT INTO snapshots VALUES(?,?,?,?,?,?)",
                  (iid, seat, bid, pos, encode(frame), frame["journalMax"]))
    for row in log["journal"]:
        meta = row["meta"]
        bid = str(meta["beat_id"]) if "beat_id" in meta else None
        actor = seat if "cmd_id" in meta else None
        c.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?)",
                  (iid, row["id"], bid, actor, row["entry_type"], encode(row),
                   timestamp(row["created_at"])))
    c.execute("INSERT INTO receipts VALUES(?,?,?,1)", (iid, seat, len(frames)))


def publish(c, staging, owner, log, book, credits, legacy, frames, receipts):
    iid, table, seat, edition = uid(), uid(), uid(), uid()
    now = int(time.time())
    result = dict(instanceId=iid, editionId=edition, seat=seat, sourceSha256=SOURCE,
                  frames=len(frames), **{key: len(log[key]) for _, key, _ in TABLES})
    if owner is None:
        require(not c.execute("SELECT 1 FROM principals LIMIT 1").fetchone(),
                "existing database requires --principal")
        owner = uid()
        result["recovery"] = secrets.token_urlsafe(32)
        c.execute("INSERT INTO principals(id,recovery,created) VALUES(?,?,?)",
                  (owner, sha(encode(result["recovery"]).encode()), now))
    require(c.execute("SELECT 1 FROM principals WHERE id=?", (owner,)).fetchone(),
            "unknown principal")
    result["principal"] = owner
    policy = sha(encode([SOURCE, owner, legacy]).encode())
    require(not c.execute("SELECT 1 FROM bound_editions WHERE policy_digest=?",
                          (policy,)).fetchone(), "already imported for this reader")
    entries = transcript(log["journal"], frames)
    start, end = entries[0]["created"], entries[-1]["created"]
    content = dict(
        format="storybooks.edition/1", editionId=edition, title=book["title"],
        perspective="personal", chapters=[dict(number=1, title=book["title"], first="e1")],
        entries=entries, frames=frames, media=[], credits=credits,
        source=dict(sha256=SOURCE, seatMap={legacy: seat}, receipts=receipts,
                    commands=len(log["commands"]), beats=len(log["beats"])),
        colophon=dict(durationSeconds=end-start, signatures=[]),
    )
    digest = stage(staging, encode(dict(edition_id=edition, content=content,
                                        allow_download=False)).encode())
    # Closed tables cannot be joined by code. The source hash pins the original
    # evidence independently of later changes to the installed book or rules.
    c.execute("INSERT INTO tables VALUES(?,?,?,'open','closed',1,1,?)",
              (table, uid(), book["title"], start))
    c.execute(
        """INSERT INTO book_instances
           (id,table_id,generation,book_id,book_version,book_digest,ruleset_id,
            ruleset_version,ruleset_digest,contract_version,manual_digest,phase,
            frontier,created_at,started_at,ended_at,sign_until,sealed_at,ending_json)
           VALUES(?,?,1,?,?,?,?,?,?,1,?,'bound',?,?,?,?,?,?,?)""",
        (iid, table, book["id"], book["version"], SOURCE, book["ruleset"]["id"],
         book["ruleset"]["version"], SOURCE, SOURCE, len(frames), start, start,
         end, end, now, encode(entries[-1]["text"])),
    )
    c.execute(
        """INSERT INTO members
           (instance_id,id,principal_id,display_name,role,status,joined_at,closed_at)
           VALUES(?,?,?,?,'player','active',?,?)""",
        (iid, seat, owner, log["investigator"]["name"], start, end),
    )
    store_rows(c, iid, seat, log, frames)
    c.execute("INSERT INTO bound_editions VALUES(?,?,?,?,?,?,1,?,?,?)",
              (edition, iid, "seat/" + seat, seat, entries[-1]["sourceId"], policy,
               digest, digest, now))
    c.execute("INSERT INTO edition_grants VALUES(?,?,?,NULL)", (edition, owner, now))
    for path in staging.iterdir():
        target = staging.parent / path.name
        if target.exists():
            require(not target.is_symlink() and sha(target.read_bytes()) == path.name,
                    "existing archive failed integrity check")
        else:
            os.link(path, target)
    fd = os.open(staging.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return result


def import_b445t2(rehearsal, session_log, frames, db, data_dir, *, principal=None, book=None):
    """Import a verified archive once for one reader. Inputs are opened read-only."""
    rehearsal, session_log, frames, db, data_dir = map(
        Path, (rehearsal, session_log, frames, db, data_dir))
    require(db.resolve() not in (rehearsal.resolve(), session_log.resolve(), frames.resolve()),
            "source and destination must differ")
    raw = session_log.read_bytes()
    require(sha(raw) == SOURCE, "unexpected session log digest")
    log = json.loads(raw)
    manifest, credits = book_metadata(Path(book) if book else None,
                                      log["game_state"]["campaign_title"])
    archive = data_dir / "editions"
    archive.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archive) as tmp:
        staging = Path(tmp)
        uri = rehearsal.resolve().as_uri() + "?mode=ro&immutable=1"
        with closing(sqlite3.connect(uri, uri=True)) as src:
            verified = reconcile(src, log, staging, frames)
        db.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(db)) as c, c:
            c.execute("PRAGMA foreign_keys=ON")
            version = c.execute("PRAGMA user_version").fetchone()[0]
            require(version in (0, 1), "unknown target schema")
            if not version:
                ddl = (ROOT / "src/storybooks/platform/schema.sql").read_text(encoding="utf8")
                c.executescript("BEGIN IMMEDIATE;\n" + ddl + "\nPRAGMA user_version=1;")
            else:
                c.execute("BEGIN IMMEDIATE")
            return publish(c, staging, principal, log, manifest, credits, *verified)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("rehearsal", "session-log", "frames", "db", "data-dir"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--principal", help="Existing reader principal ID")
    parser.add_argument("--book", type=Path, help="Private pack directory")
    print(encode(import_b445t2(**vars(parser.parse_args()))))
