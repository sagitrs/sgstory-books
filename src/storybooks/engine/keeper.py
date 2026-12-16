import json

from ..platform.ports import Error, check, dump, plain, uid
from . import facts, intents, projection, release


def inbox(x):
    chars = []
    for r in x.sql("SELECT * FROM characters WHERE instance_id=:i AND status='locked'"):
        sid = r["seat_id"]
        chars.append(
            dict(
                seat=sid,
                sheet=x.pack.system.display(json.loads(r["sheet_json"])),
                binding=json.loads(r["binding_json"]),
                known=sorted(projection.knowledge(x, sid)),
                restricted=sorted(projection.restricted(x, sid)),
                inventory=[
                    dict(v)
                    for v in x.sql(
                        "SELECT * FROM inventory WHERE instance_id=:i AND seat=:s",
                        s=sid,
                    )
                ],
                grants=[
                    v[0]
                    for v in x.sql(
                        "SELECT asset FROM unlocks WHERE instance_id=:i AND seat=:s AND revoked IS NULL",
                        s=sid,
                    )
                ],
                journal=list(reversed(list(projection.journal(x, sid, 2**62, 10)))),
            )
        )
    notes = x.one("SELECT data,rev FROM kp_notes WHERE instance_id=:i")
    pending = intents.pending(x)
    for cmd in pending:
        cmd["untrusted"] = json.loads(cmd.pop("payload"))
    return dict(
        epoch=x.row["epoch"],
        worldVersion=x.row["world_version"],
        actor=pending[0]["seat"] if pending else None,
        eligibleActions=x.pack.system.describe("pregen_only")["actions"],
        pending_commands=pending,
        characters=chars,
        world=facts.world(x),
        notes=json.loads(notes[0]) if notes else {},
        notesRev=notes[1] if notes else 0,
        tail=[
            json.loads(r[0])
            for r in x.sql(
                "SELECT payload FROM beats WHERE instance_id=:i AND status='queued' ORDER BY position"
            )
        ],
    )


def operate(x, op, b):
    check(x.row["phase"] == "reading", 409, "inactive")
    if op == "inbox":
        return inbox(x)
    if op == "scenario":
        return dict(
            world=x.pack.world,
            extensions=[s.descriptor for s in x.pack.capabilities.values()],
            manualComponents=x.pack.components,
        )
    if op == "recover":
        check(x.row["epoch"] == b["epoch"] and intents.pending(x), 409, "stale_command")
        x.sql("UPDATE book_instances SET epoch=epoch+1 WHERE id=:i")
        x.sql(
            """UPDATE command_slots SET epoch=:e WHERE instance_id=:i AND command_id IN
            (SELECT id FROM commands WHERE instance_id=:i AND status='pending')""",
            e=x.row["epoch"],
        )
        return dict(epoch=x.row["epoch"])
    p = intents.fence(x, b)
    ids = [q["id"] for q in p]
    sid = p[0]["seat"]
    if op == "roll":
        sheet = json.loads(
            x.one(
                "SELECT sheet_json FROM characters WHERE instance_id=:i AND seat_id=:s",
                s=sid,
            )[0]
        )
        card, patch = x.pack.system.resolve(b["check"], sheet)
        card = dict(card, inputs=b["check"])
        key = uid()
        x.sql(
            "INSERT INTO rolls VALUES(:i,:k,:c,:e,:inputs,:card,0)",
            k=key,
            c=ids[0],
            e=b["epoch"],
            inputs=dump(b["check"]),
            card=dump(card),
        )
        return dict(rollId=key, card=card, patch=patch)
    if op in ("notes", "update_notes"):
        row = x.one("SELECT * FROM kp_notes WHERE instance_id=:i")
        rev = row["rev"] if row else 0
        check(b["notesRev"] == rev, 409, "notes_changed")
        data = json.loads(row["data"]) if row else {}
        data.update(b["patch"])
        x.sql(
            "INSERT OR REPLACE INTO kp_notes VALUES(:i,:d,:r)", d=dump(data), r=rev + 1
        )
        return dict(notesRev=rev + 1)
    if op in ("mask", "set_masks"):
        check(b["worldVersion"] == x.row["world_version"], 409, "review")
        seq = x.event("masks", b["masks"])
        facts.apply(x, dict(masks=b["masks"]), seq)
        for seat in x.players():
            projection.guard(x, seat, projection.frame(x, seat))
        x.sql("UPDATE book_instances SET world_version=world_version+1 WHERE id=:i")
        x.sql(
            "UPDATE intents SET status='review',revision=revision+1 WHERE instance_id=:i AND status='queued'"
        )
        return dict(worldVersion=x.row["world_version"])
    if op == "preview":
        x.sql("SAVEPOINT preview")
        try:
            return dict(
                views=release.queue(x, b["beats"], b.get("replace", False), ids, True)
            )
        finally:
            x.sql("ROLLBACK TO preview")
            x.sql("RELEASE preview")
    if op == "publish":
        release.queue(x, b["beats"], b.get("replace", False), ids)
    elif op == "reject":
        reason = plain(b["reason"], 500)
        projection.guard(x, sid, reason)
        x.event("reject", dict(text=reason), sid)
        if p[0]["kind"] == "action":
            x.sql(
                "UPDATE intents SET status='rejected',reason=:r,revision=revision+1 WHERE instance_id=:i AND status='active'",
                r=reason,
            )
            x.sql(
                "UPDATE book_instances SET turn_state='plan',active_intent_id=NULL WHERE id=:i"
            )
        else:
            turn = (
                "awaiting_choice" if p[0]["kind"] in ("respond", "choose") else "story"
            )
            x.sql("UPDATE book_instances SET turn_state=:t WHERE id=:i", t=turn)
    else:
        raise Error()
    x.sql(
        "UPDATE commands SET status='processed' WHERE instance_id=:i AND status='pending'"
    )
    if op == "reject":
        intents.promote(x)
        return dict(rejected=True)
    return release.release(
        x, x.players() if p[0]["kind"] == "action" else [q["seat"] for q in p]
    )
