import json

from ..platform.assets import verified
from ..platform.ports import Error, check
from . import capabilities, casting, intents, keeper, lifecycle, projection, release
from .catalog import synopsis
from .chronicle.compiler import Archive
from .context import Context


class Engine(Archive):
    def books(self):
        return [synopsis(p) for p in self.catalog.latest.values()]

    def selection(self, key):
        pack = self.build(key)
        return pack.pins, pack.manifest["public"]["players"]["max"]

    def capacity(self, i):
        return self.resolve(i).manifest["public"]["players"]["max"]

    def build(self, key):
        return self.catalog.build(key)

    def resolve(self, i):
        return self.catalog.resolve(i)

    def context(self, c, i):
        return Context(c, i["id"], self.resolve(i), self.key)

    def keeper(self, c, i, op, b):
        return keeper.operate(self.context(c, i), op, b)

    def public(self, digest):
        for pack in self.catalog.releases.values():
            for a in pack.assets.values():
                if a["public"] and a["sha256"] == digest:
                    return verified(pack.root, a)
        raise Error()

    def media(self, c, i, g):
        x = self.context(c, i)
        sid = g["seat"]
        snap = projection.cursor(x, sid)
        snap_data = json.loads(snap["data"]) if snap else None
        live_frame = (
            projection.frame(x, sid)
            if (snap and snap["position"] == i["frontier"] and i["phase"] == "reading")
            else None
        )
        allowed_ids = set(snap_data["assets"]) if snap_data else set()
        if snap_data:
            allowed_ids |= projection.frame_assets(
                snap_data.get("surfaces", {}).get("frame")
            )
        if live_frame:
            allowed_ids |= projection.frame_assets(live_frame)
        if not (
            i["generation"] == g["generation"]
            and i["phase"] in ("reading", "epilogue")
            and snap
            and snap["position"] == g["cursor"]
            and projection.policy(x, sid) == g["policy"]
            and (
                g["asset"] in allowed_ids
                or capabilities.hook_media_allowed(x, sid, g["asset"])
            )
            and projection.media_allowed(
                x,
                sid,
                g["asset"],
                dict(surfaces=dict(frame=live_frame)) if live_frame else snap_data,
            )
        ):
            raise Error()
        return verified(x.pack.root, x.pack.assets[g["asset"]])

    def instance(self, c, i, m, session, method, path, b, rev):
        x = self.context(c, i)
        sid = m["id"]
        if method == "GET" and path == ["state"]:
            return projection.state(x, m, session)
        if method == "POST" and path == ["transitions"]:
            check(rev == i["table_rev"], 409, "revision", rev=i["table_rev"])
            return lifecycle.transition(x, m, b["op"])
        if method == "POST" and path == ["members", sid, "activity"]:
            return lifecycle.activity(x, m, b["status"])
        if m["status"] != "active":
            raise Error()
        if path[0] == "keeper" and len(path) == 2 and m["role"] == "keeper":
            if (
                method not in ("GET", "POST")
                or path[1] == "recover"
                or (method == "GET") != (path[1] in ("inbox", "scenario"))
            ):
                raise Error()
            return keeper.operate(x, path[1], b)
        if method == "POST" and path == ["epilogue", "close"]:
            return lifecycle.close(x, m, b)
        if i["phase"] == "casting":
            if method == "POST" and path == ["members", sid, "take-keeper"]:
                return casting.take_keeper_seat(x, m)
            if method == "GET" and path == ["cast"]:
                return casting.roster(x, m)
            if method == "GET" and path == ["chargen"]:
                return casting.descriptor(x)
            if path[0] == "characters":
                return casting.character(x, m, method, path[1:], b, rev)
            if method == "POST" and path == ["members", sid, "ready"]:
                return casting.ready(x, m, b)
        if m["role"] != "player":
            raise Error()
        if method == "POST" and path == ["receipts"]:
            return release.receipt(x, sid, b)
        if (
            path[0] == "capabilities"
            and len(path) == 3
            and (method, path[2]) in [("GET", "read"), ("POST", "intents")]
        ):
            return capabilities.dispatch(
                x, sid, session, path[1], path[2], b, member=m
            )
        if method == "POST" and path == ["intents"]:
            return intents.mutate(x, sid, b)
        if (
            method == "POST"
            and len(path) == 3
            and path[0] == "intents"
            and path[2] == "actions"
        ):
            return intents.mutate(x, sid, b, path[1])
        raise Error()
