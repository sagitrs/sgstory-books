"""Ordered release and preview share the same reducer and audience checks."""

import json

from ..platform import auth
from ..platform.ports import check, dump, now, plain, uid
from . import facts, intents, projection, spatial


def apply(x, key, b, pos):
    check(
        b.keys()
        <= {
            "type",
            "text",
            "speaker",
            "to",
            "options",
            "refs",
            "effects",
            "ending",
            "rollId",
        }
    )
    kind = b["type"]
    check(kind in ("narration", "choice", "response", "decision", "dialogue"))
    check(
        ("ending" not in b or (kind == "decision" and "to" not in b))
        and ("options" in b) == (kind == "choice")
    )
    if "to" in b:
        check(b["to"] in x.players())
    if kind in ("choice", "response"):
        check(
            "to" in b
            and x.one(
                "SELECT 1 FROM members WHERE instance_id=:i AND id=:s AND status='active'",
                s=b["to"],
            )
        )
    if kind == "choice":
        check(0 < len(b["options"]) == len({o["id"] for o in b["options"]}) <= 20)
    seq = x.event(kind, b, beat=key)
    card = None
    if "rollId" in b:
        card = json.loads(
            x.one(
                "SELECT card FROM rolls WHERE instance_id=:i AND id=:k", k=b["rollId"]
            )[0]
        )
    changes = facts.apply(x, b.get("effects", {}), seq, card)
    return {
        sid: projection.capture(x, sid, key, b, pos, seq, card, changes.get(sid, []))
        for sid in x.players()
    }


def queue(x, beats, replace=False, commands=(), preview=False):
    check(isinstance(beats, (list, tuple)) and len(beats) <= 100)
    tail = (
        []
        if replace
        else [
            json.loads(r[0])
            for r in x.sql(
                "SELECT payload FROM beats WHERE instance_id=:i AND status='queued' ORDER BY position"
            )
        ]
    )
    batch = list(beats) + tail
    check(
        batch
        and len(batch) <= 100
        and batch[-1]["type"] in ("choice", "response", "decision")
    )
    check(all(b["type"] != "decision" for b in batch[:-1]))
    for b in beats:
        if "rollId" in b:
            roll = x.one(
                "SELECT * FROM rolls WHERE instance_id=:i AND id=:k AND used=0",
                k=b["rollId"],
            )
            check(
                roll
                and roll["epoch"] == x.row["epoch"]
                and roll["command_id"] in commands,
                409,
                "invalid_roll",
            )
            x.sql(
                "UPDATE rolls SET used=1 WHERE instance_id=:i AND id=:k", k=b["rollId"]
            )
    x.sql("DELETE FROM beats WHERE instance_id=:i AND status='queued'")
    start = x.row["frontier"] + 1
    for pos, b in enumerate(batch, start):
        x.sql(
            "INSERT INTO beats VALUES(:i,:k,:pos,'queued',:p)",
            k=uid(),
            pos=pos,
            p=dump(b),
        )
    x.sql("SAVEPOINT simulate")
    views = []
    try:
        for r in x.sql(
            "SELECT * FROM beats WHERE instance_id=:i AND status='queued' ORDER BY position"
        ):
            data = apply(x, r["id"], json.loads(r["payload"]), r["position"])
            if preview:
                views.append(
                    {s: projection.narrow(x, s, v).data for s, v in data.items()}
                )
    finally:
        x.sql("ROLLBACK TO simulate")
        x.sql("RELEASE simulate")
    return views


def release(x, readers, opening=False):
    pos = x.row["frontier"] + 1
    r = x.one(
        "SELECT * FROM beats WHERE instance_id=:i AND status='queued' AND position=:p",
        p=pos,
    )
    check(r, 409, "no_tail")
    b = json.loads(r["payload"])
    apply(x, r["id"], b, pos)
    x.sql(
        "UPDATE beats SET status='released' WHERE instance_id=:i AND id=:k", k=r["id"]
    )
    turn = {
        "choice": "awaiting_choice",
        "response": "awaiting_choice",
        "decision": "plan",
    }.get(b["type"], "story")
    x.sql(
        "UPDATE book_instances SET frontier=:p,turn_state=:t WHERE id=:i", p=pos, t=turn
    )
    for sid in readers:
        if not x.one(
            "SELECT 1 FROM members WHERE instance_id=:i AND id=:s AND status='active'",
            s=sid,
        ):
            continue
        x.sql("INSERT OR REPLACE INTO receipts VALUES(:i,:s,:p,0)", s=sid, p=pos)
    if b["type"] == "decision" and not opening:
        intents.finish(x, "ending" in b)
        if "ending" in b:
            end = now()
            x.sql(
                """UPDATE book_instances SET phase='epilogue',turn_state=NULL,epoch=epoch+1,
                ended_at=:t,sign_until=:until,ending_json=:e WHERE id=:i""",
                t=end,
                until=end + 86400,
                e=dump(b["ending"]),
            )
            x.sql(
                "UPDATE chapters SET last_seq=(SELECT max(seq) FROM events WHERE instance_id=:i),closed_at=:t WHERE instance_id=:i AND closed_at IS NULL",
                t=end,
            )
            auth.revoke(x.c, x.id)
        else:
            intents.promote(x)
    return dict(beatId=r["id"])


def receipt(x, sid, b):
    row = x.row
    snap = projection.cursor(x, sid)
    check(
        row["phase"] in ("reading", "epilogue")
        and snap
        and snap["beat"] == b["beatId"],
        409,
        "stale_receipt",
    )
    pos = snap["position"]
    op = b["op"]
    if pos < row["frontier"]:
        check(op == "continue", 409, "catch_up")
        x.sql(
            "UPDATE receipts SET cursor=cursor+1,ack=0 WHERE instance_id=:i AND seat=:s",
            s=sid,
        )
        intents.promote(x)
        return dict(cursor=pos + 1)
    check(row["phase"] == "reading", 409, "ended")
    turn = row["turn_state"]
    if op == "ack":
        x.sql("UPDATE receipts SET ack=1 WHERE instance_id=:i AND seat=:s", s=sid)
        intents.promote(x)
    elif op == "continue":
        check(turn == "story", 409, "wait")
        return release(x, [sid])
    else:
        data = json.loads(
            x.one(
                "SELECT payload FROM beats WHERE instance_id=:i AND id=:k",
                k=b["beatId"],
            )[0]
        )
        check(not any(p["seat"] == sid for p in intents.pending(x)), 409, "pending")
        payload = dict(beatId=b["beatId"])
        if turn == "awaiting_choice":
            check(data["to"] == sid, 403, "wait")
            if data["type"] == "choice":
                check(op == "choose")
                option = next(
                    (
                        o
                        for o in data["options"]
                        if spatial.opaque(x, sid, b["beatId"], o["id"])
                        == b["optionHandle"]
                    ),
                    None,
                )
                check(option)
                payload.update(choice=option["id"], text=option["label"])
            else:
                check(op == "respond")
        else:
            check(turn in ("story", "story_wait") and op in ("interject", "propose"))
        if "text" not in payload:
            payload["text"] = plain(b["text"], 500)
        projection.guard(x, sid, payload["text"])
        intents.command(x, sid, op, payload)
        x.sql("UPDATE book_instances SET turn_state='story_wait' WHERE id=:i")
    return dict(cursor=pos)
