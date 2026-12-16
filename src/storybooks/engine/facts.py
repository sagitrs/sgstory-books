import json

from ..platform.ports import check, dump
from . import capabilities, masks
from .contracts import freeze


def world(x):
    return {
        r[0]: json.loads(r[1])
        for r in x.sql("SELECT key,value FROM world_facts WHERE instance_id=:i")
    }


def apply(x, e, seq, card=None):
    fields = {
        "scene",
        "facts",
        "sheets",
        "inventory",
        "knowledge",
        "unlocks",
        "forget",
        "masks",
        "extensions",
        "revokeKnowledge",
        "revokeAssets",
    }
    check(e.keys() <= fields)
    players = x.players()
    changes = {}

    def update_sheets(patches, commit):
        for sid, patch in patches.items():
            check(sid in players)
            sheet = json.loads(
                x.one(
                    "SELECT sheet_json FROM characters WHERE instance_id=:i AND seat_id=:s",
                    s=sid,
                )[0]
            )
            updated, changes[sid] = x.pack.system.apply(sheet, patch)
            if not commit:
                continue
            x.sql(
                "UPDATE characters SET sheet_json=:d WHERE instance_id=:i AND seat_id=:s",
                d=dump(updated),
                s=sid,
            )

    update_sheets(e.get("sheets", {}), not x.pack.hooks)
    state = world(x)
    if x.pack.hooks:
        snapshot = freeze(state)
        check(not x.pack.hooks.validate(snapshot, freeze(e)))
        e = x.pack.hooks.reduce(
            snapshot, freeze(e), freeze([card] if card else [])
        ).effects
        check(e.keys() <= fields)
        changes.clear()
        update_sheets(e.get("sheets", {}), True)
    authored = x.pack.world
    updates = {
        **e.get("facts", {}),
        **capabilities.effects(x.pack, e.get("extensions", ())),
    }
    for k, v in updates.items():
        check(k in authored["facts"] and type(v) is type(authored["facts"][k]))
    if "scene" in e:
        check(e["scene"] in authored["scenes"])
        updates["@scene"] = e["scene"]
    for k, v in updates.items():
        x.sql(
            "INSERT OR REPLACE INTO world_facts VALUES(:i,:k,:v,:n)",
            k=k,
            v=dump(v),
            n=seq,
        )
    if "masks" in e:
        masks.apply(x, updates.get("@scene", state.get("@scene")), e["masks"])
    for field, table, column, index in [
        ("knowledge", "knowledge", "fact", authored.get("secrets", {})),
        ("unlocks", "unlocks", "asset", x.pack.assets),
        ("forget", "recognition", "subject", authored.get("subjects", {})),
        ("revokeKnowledge", "knowledge", "fact", authored.get("secrets", {})),
        ("revokeAssets", "unlocks", "asset", x.pack.assets),
    ]:
        for who, keys in e.get(field, {}).items():
            check(who in players or who == "*")
            for sid in players if who == "*" else [who]:
                for key in keys:
                    check(key in index)
                    if field.startswith("revoke"):
                        x.sql(
                            f"UPDATE {table} SET revoked=:n WHERE instance_id=:i AND seat=:s AND {column}=:k",
                            s=sid,
                            k=key,
                            n=seq,
                        )
                    else:
                        x.sql(
                            f"INSERT OR REPLACE INTO {table} VALUES(:i,:s,:k,:n,NULL)",
                            s=sid,
                            k=key,
                            n=seq,
                        )
    for move in e.get("inventory", ()):
        check(move.keys() <= {"seat", "instance", "item", "delta", "position"})
        sid, key = move["seat"], move["instance"]
        check(
            sid in players
            and move["item"] in authored["items"]
            and type(move["delta"]) is int
        )
        old = x.one(
            "SELECT * FROM inventory WHERE instance_id=:i AND seat=:s AND item_instance=:k",
            s=sid,
            k=key,
        )
        count = (old["count"] if old else 0) + move["delta"]
        check(count >= 0 and (not old or old["item"] == move["item"]))
        x.sql(
            "INSERT OR REPLACE INTO inventory VALUES(:i,:s,:k,:item,:count,:pos,:n)",
            s=sid,
            k=key,
            item=move["item"],
            count=count,
            pos=move.get("position"),
            n=seq,
        )
    return changes
