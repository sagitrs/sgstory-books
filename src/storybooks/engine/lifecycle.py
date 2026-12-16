import json

from ..platform.ports import check, dump, now, plain
from . import casting, facts, projection, release
from .contracts import StartBundle, freeze


def start(x):
    issues = casting.blockers(x)
    check(not issues, 409, "blocked", reasons=issues)
    world = x.pack.world
    bundles = []
    for r in x.sql("SELECT * FROM characters WHERE instance_id=:i"):
        binding = freeze(json.loads(r["binding_json"]))
        bundles.append(
            StartBundle(
                r["seat_id"],
                r["id"],
                freeze(json.loads(r["sheet_json"])),
                binding,
                world["start"],
                binding.get("items", ()),
            )
        )
    ts = now()
    x.sql(
        "UPDATE book_instances SET phase='reading',turn_state='plan',started_at=:ts WHERE id=:i",
        ts=ts,
    )
    x.sql("INSERT INTO chapters VALUES(:i,1,'第一章',1,NULL,:ts,NULL)", ts=ts)
    if x.pack.hooks:
        bound = x.pack.hooks.bind(
            tuple(bundles), x.pack.cast, freeze(x.pack.manifest.get("constraints", {}))
        )
        check(
            {v.seat_id for v in bound} == set(x.players())
            and len(bound) == len(bundles)
        )
        bundles = bound
        for v in bundles:
            x.sql(
                "UPDATE characters SET binding_json=:d WHERE instance_id=:i AND seat_id=:s",
                d=dump(v.binding),
                s=v.seat_id,
            )
    seq = x.event("launch", [vars(v) for v in bundles])
    seed = dict(
        scene=world["start"],
        facts=world["facts"],
        knowledge={v.seat_id: v.binding.get("knowledge", ()) for v in bundles},
        unlocks={v.seat_id: v.binding.get("assets", ()) for v in bundles},
        inventory=[
            dict(seat=v.seat_id, item=k, instance=k, delta=1)
            for v in bundles
            for k in v.inventory_instances
        ],
    )
    opening = world["opening"]
    if x.pack.hooks:
        seed, opening = x.pack.hooks.seed(tuple(bundles), ())
    facts.apply(x, seed, seq)
    release.queue(x, opening)
    release.release(x, x.players(), True)


def transition(x, m, op):
    check(m["host"], 403, "host_required")
    phase = x.row["phase"]
    edges = {
        ("cover", "open"): "synopsis",
        ("synopsis", "back"): "cover",
        ("synopsis", "cast"): "casting",
        ("casting", "back"): "synopsis",
        ("casting", "start"): "reading",
    }
    check((phase, op) in edges, 409, "phase")
    if op == "start":
        start(x)
    else:
        if phase == "casting":
            x.sql(
                "UPDATE members SET ready=0 WHERE instance_id=:i AND agent_id IS NULL"
            )
        x.sql("UPDATE book_instances SET phase=:p WHERE id=:i", p=edges[phase, op])
    return dict(phase=x.row["phase"])


def close(x, m, b):
    row = x.row
    ts = now()
    check(
        row["phase"] == "epilogue" and ts < row["sign_until"] and not m["closed_at"],
        409,
        "closed",
    )
    if m["role"] == "player":
        check(
            projection.cursor(x, m["id"])["position"] == row["frontier"],
            409,
            "catch_up",
        )
    signature = {}
    if b.get("signature"):
        signature["name"] = plain(b["signature"], 24)
        for sid in x.players():
            projection.guard(x, sid, signature)
    if b.get("stampId"):
        check(b["stampId"] in x.pack.manifest.get("stamps", ()))
        signature["stamp"] = b["stampId"]
    x.sql(
        "UPDATE members SET signature_json=:d,closed_at=:ts WHERE instance_id=:i AND id=:s",
        d=dump(signature),
        ts=ts,
        s=m["id"],
    )
    return dict(closed=True)


def activity(x, m, status):
    """Pause voluntarily without surrendering the seat or advancing its cursor."""
    check(m["role"] == "player" and x.row["phase"] == "reading", 409, "inactive")
    check(status in ("active", "paused"))
    if status == "paused":
        check(
            x.row["turn_state"] in ("plan", "awaiting_kp")
            and not x.one(
                "SELECT 1 FROM intents WHERE instance_id=:i AND seat=:s AND status='active'",
                s=m["id"],
            ),
            409,
            "finish_turn",
        )
        check(
            x.one(
                "SELECT 1 FROM members WHERE instance_id=:i AND id!=:s AND role='player' AND status='active'",
                s=m["id"],
            ),
            409,
            "last_player",
        )
        x.sql("DELETE FROM media_grants WHERE instance_id=:i AND seat=:s", s=m["id"])
    x.sql(
        "UPDATE members SET status=:status WHERE instance_id=:i AND id=:s",
        status=status,
        s=m["id"],
    )
    from .intents import promote

    promote(x)
    return dict(status=status)
