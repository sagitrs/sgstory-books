import json

from ..platform.ports import check, dump, now, plain, uid
from . import projection, spatial


def pending(x):
    return [
        dict(r)
        for r in x.sql("""SELECT c.id,c.seat,c.kind,c.payload,s.epoch,s.intent_id
        FROM commands c JOIN command_slots s ON c.instance_id=s.instance_id AND c.id=s.command_id
        WHERE c.instance_id=:i AND c.status='pending' ORDER BY c.rowid""")
    ]


def fence(x, b):
    row = x.row
    p = pending(x)
    check(
        row["phase"] == "reading"
        and p
        and row["epoch"] == b.get("epoch")
        and [q["id"] for q in p] == [b.get("cmd_id"), *b.get("extra_cmd_ids", [])]
        and all(
            q["epoch"] == row["epoch"] and q["intent_id"] == row["active_intent_id"]
            for q in p
        ),
        409,
        "stale_command",
    )
    return p


def command(x, sid, kind, data):
    row = x.row
    key = uid()
    x.sql(
        "INSERT INTO commands VALUES(:i,:k,:s,:kind,:data,'pending',:ts)",
        k=key,
        s=sid,
        kind=kind,
        data=dump(data),
        ts=now(),
    )
    x.sql(
        "INSERT INTO command_slots VALUES(:i,:k,:a,:e)",
        k=key,
        a=row["active_intent_id"],
        e=row["epoch"],
    )
    text = data.get("detail", data.get("text", ""))
    if "capability" in data:
        cap = data["capability"]
        spec = x.pack.capabilities[cap["id"]].descriptor
        text = " ".join(
            str(v)
            for k, v in cap["input"].items()
            if spec["intent"]["properties"][k] != "handle"
        )
    x.event(kind, dict(text=text), sid)


def promote(x):
    row = x.row
    if row["turn_state"] != "plan" or row["active_intent_id"]:
        return
    if x.one(
        """SELECT 1 FROM receipts r JOIN members m ON r.instance_id=m.instance_id AND r.seat=m.id
        WHERE r.instance_id=:i AND status='active' AND cursor<:f""",
        f=row["frontier"],
    ):
        return
    head = x.one("""SELECT a.* FROM intents a JOIN members m ON a.instance_id=m.instance_id AND a.seat=m.id
        WHERE a.instance_id=:i AND a.status IN ('queued','review') AND m.status='active' ORDER BY priority LIMIT 1""")
    if not head or head["status"] != "queued" or head["base"] != row["world_version"]:
        return
    x.sql(
        "UPDATE intents SET status='active',revision=revision+1 WHERE instance_id=:i AND id=:k",
        k=head["id"],
    )
    x.sql(
        "UPDATE book_instances SET turn_state='awaiting_kp',active_intent_id=:k,epoch=epoch+1 WHERE id=:i",
        k=head["id"],
    )
    command(x, head["seat"], "action", json.loads(head["payload"]))


def finish(x, terminal):
    x.sql(
        "UPDATE intents SET status='committed',revision=revision+1 WHERE instance_id=:i AND status='active'"
    )
    x.sql(
        "UPDATE intents SET status='review',revision=revision+1 WHERE instance_id=:i AND status='queued'"
    )
    if terminal:
        x.sql(
            "UPDATE intents SET status='withdrawn' WHERE instance_id=:i AND status IN ('review','yielded','rejected')"
        )
    x.sql(
        "UPDATE book_instances SET active_intent_id=NULL,world_version=world_version+1 WHERE id=:i"
    )


def canonical(x, sid, b):
    check(b.get("actionId", "act") in x.pack.system.describe("pregen_only")["actions"])
    target = spatial.target(
        projection.frame(x, sid), b.get("target", {"kind": "ambient"})
    )
    check("effects" not in b and "skill_val" not in b)
    data = dict(
        actionId=b.get("actionId", "act"), target=target, detail=plain(b["detail"], 500)
    )
    if b.get("itemHandle"):
        check(
            any(
                spatial.opaque(x, sid, r[0]) == b["itemHandle"]
                for r in x.sql(
                    """SELECT item_instance FROM inventory
            WHERE instance_id=:i AND seat=:s AND count>0 AND position IS NULL""",
                    s=sid,
                )
            ),
            409,
            "item_changed",
        )
        data["itemHandle"] = b["itemHandle"]
    projection.guard(x, sid, data)
    return data


def mutate(x, sid, b, key=None, cap=None):
    row = x.row
    check(
        row["turn_state"] in ("plan", "awaiting_kp")
        and projection.cursor(x, sid)["position"] == row["frontier"],
        409,
        "catch_up",
    )
    op = b["op"] if key else "submit"
    own = x.one(
        "SELECT * FROM intents WHERE instance_id=:i AND seat=:s AND status IN ('active','queued','review','yielded','rejected')",
        s=sid,
    )
    check(
        (not key and not own)
        or (
            key
            and own
            and own["id"] == key
            and own["revision"] == b["revision"]
            and own["status"] != "active"
        ),
        409,
        "intent_changed",
    )
    rank = x.one(
        "SELECT coalesce(max(priority),0)+1 FROM intents WHERE instance_id=:i"
    )[0]
    if op in ("withdraw", "yield"):
        x.sql(
            "UPDATE intents SET status=:state,priority=:p,revision=revision+1 WHERE instance_id=:i AND id=:k",
            state="withdrawn" if op == "withdraw" else "yielded",
            p=rank,
            k=key,
        )
    else:
        check(
            op in ("submit", "revise", "reconfirm")
            and (op == "submit") == (key is None)
        )
        check(b["baseWorldVersion"] == row["world_version"], 409, "review")
        if op == "reconfirm":
            check(own["status"] in ("review", "yielded"))
            b = json.loads(own["payload"])
            if "capability" in b:
                from .capabilities import offers

                cap = b["capability"]
                check(
                    any(s.id == cap["id"] for s in offers(x, sid, "").values()),
                    409,
                    "offer_changed",
                )
        data = dict(capability=cap) if cap else canonical(x, sid, b)
        if cap:
            projection.guard(x, sid, cap["input"])
        if own:
            x.sql(
                """UPDATE intents SET status='queued',reason=NULL,priority=:p,revision=revision+1,base=:v,payload=:d
                WHERE instance_id=:i AND id=:k""",
                p=rank if own["status"] == "yielded" else own["priority"],
                v=row["world_version"],
                d=dump(data),
                k=key,
            )
        else:
            key = uid()
            x.sql(
                "INSERT INTO intents VALUES(:i,:k,:s,:p,1,:v,'queued',:d,NULL)",
                s=sid,
                k=key,
                p=rank,
                v=row["world_version"],
                d=dump(data),
            )
    promote(x)
    return dict(
        x.one(
            "SELECT id,status,revision FROM intents WHERE instance_id=:i AND id=:k",
            k=key,
        )
    )
