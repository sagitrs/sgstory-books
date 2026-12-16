import hmac

from ..platform.ports import check, dump
from . import masks


def opaque(x, seat, *parts):
    return hmac.digest(x.key, dump([x.id, seat, *parts]).encode(), "sha256").hex()[:32]


def contains(obj, x, y):
    return any(
        ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1
        for cx, cy, rx, ry in obj["shapes"]
    )


def hit(view, x, y):
    check(0 <= x <= 100 and 0 <= y <= 100)
    candidates = [
        m for m in view["masks"] if m["state"] != "cleared" and contains(m, x, y)
    ]
    if candidates:
        return min(candidates, key=lambda m: m["state"] != "fog")
    return next((h for h in view["hotspots"] if contains(h, x, y)), None)


def views(x, seat, scene, known):
    data = x.pack.world["scenes"][scene]
    overrides = masks.load(x, scene, seat)
    result = []
    for direction, v in data["views"].items():

        def handle(obj, direction=direction):
            return opaque(x, seat, scene, direction, obj["id"])

        active = [
            dict(m, state=overrides.get(m["id"], m["state"]))
            for m in v.get("masks", ())
        ]
        active = [m for m in active if m["state"] != "cleared"]
        zones = [
            dict(
                handle=handle(m), state=m["state"], shapes=m["shapes"], label="遮挡区域"
            )
            for m in active
        ]
        targets = []
        for obj in v.get("hotspots", ()):
            if any(
                obj["id"] in m.get("covers", ()) or contains(m, *obj["shapes"][0][:2])
                for m in active
            ):
                continue
            label = (
                obj["label"] if obj.get("requires") in known | {None} else "未知目标"
            )
            targets.append(dict(handle=handle(obj), shapes=obj["shapes"], label=label))
        entry = dict(dir=direction, masks=zones, hotspots=targets)
        if "asset" in v:
            entry["asset"] = v["asset"]
        if getattr(x.pack.hooks, "project_view", None):
            from .capabilities import reader_context

            extra = x.pack.hooks.project_view(reader_context(x, seat), scene, direction)
            if isinstance(extra, dict):
                if "asset" in extra:
                    entry["asset"] = extra["asset"]
                if "layers" in extra:
                    entry["layers"] = list(extra["layers"])
                if "alt" in extra:
                    entry["alt"] = extra["alt"]
        result.append(entry)
    return dict(scene=data["label"], sceneId=scene, defaultDir=data["default"], views=result)


def target(frame, t):
    kind = t.get("kind", "point")
    if kind in ("self", "ambient"):
        return dict(kind=kind)
    view = next((v for v in frame["views"] if v["dir"] == t["dir"]), None)
    check(view and kind in ("point", "zone", "hotspot"), 409, "target_changed")
    obj = hit(view, t["x"], t["y"])
    actual = "point" if not obj else "zone" if "state" in obj else "hotspot"
    check(
        t.get("handle") == (obj or {}).get("handle") and kind == actual,
        409,
        "target_changed",
    )
    return dict(
        kind=actual,
        dir=t["dir"],
        x=t["x"],
        y=t["y"],
        handle=t.get("handle"),
        label=(obj or {}).get("label", "位置"),
    )
