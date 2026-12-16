import json

from ..platform.ports import check, dump

STATES = ("fog", "blur", "failed", "cleared")


def load(x, scene, seat):
    row = x.one(
        "SELECT masks FROM scene_memory WHERE instance_id=:i AND scene=:s", s=scene
    )
    if not row:
        return {}
    memory = json.loads(row[0])
    return {**memory.get("*", {}), **memory.get(seat, {})}


def apply(x, scene, edits):
    row = x.one(
        "SELECT masks FROM scene_memory WHERE instance_id=:i AND scene=:s", s=scene
    )
    memory = json.loads(row[0]) if row else {}
    available = [
        m
        for v in x.pack.world["scenes"][scene]["views"].values()
        for m in v.get("masks", ())
    ]
    check(set(edits) <= set(x.players()) | {"*"})
    for seat in sorted(edits):
        for key, state in edits[seat].items():
            matches = [
                m["id"] for m in available if key and key in (m["id"], m.get("group"))
            ]
            check(matches and state in STATES)
            for mid in matches:
                if seat == "*":
                    for overrides in memory.values():
                        overrides.pop(mid, None)
                memory.setdefault(seat, {})[mid] = state
    x.sql(
        "INSERT OR REPLACE INTO scene_memory VALUES(:i,:s,:m)", s=scene, m=dump(memory)
    )
