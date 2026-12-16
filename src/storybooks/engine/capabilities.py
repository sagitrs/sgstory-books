from dataclasses import asdict
import json

from ..platform import auth
from ..platform.ports import Error, check, plain
from .contracts import SlotModel, freeze
from .spatial import opaque


def reader_context(x, sid):
    from .projection import knowledge, restricted

    facts = {
        r[0]: json.loads(r[1])
        for r in x.sql("SELECT key,value FROM world_facts WHERE instance_id=:i")
    }
    scene = facts.get("@scene")
    items = [
        dict(instance=r[0], item=r[1], count=r[2], position=r[3])
        for r in x.sql(
            "SELECT item_instance,item,count,position FROM inventory WHERE instance_id=:i AND seat=:s AND count>0",
            s=sid,
        )
    ]
    char = x.one(
        "SELECT template_id,archetype_id,sheet_json,binding_json FROM characters WHERE instance_id=:i AND seat_id=:s",
        s=sid,
    )
    member = x.one(
        "SELECT status FROM members WHERE instance_id=:i AND id=:s",
        s=sid,
    )
    receipt = x.one(
        "SELECT cursor FROM receipts WHERE instance_id=:i AND seat=:s",
        s=sid,
    )
    return freeze(
        dict(
            seat=sid,
            scene=scene,
            phase=x.row["phase"],
            active=bool(member and member["status"] == "active"),
            atFrontier=bool(receipt and receipt["cursor"] == x.row["frontier"]),
            facts=facts,
            knowledge=sorted(knowledge(x, sid)),
            restricted=sorted(restricted(x, sid)),
            players=list(x.players()),
            items=items,
            character=dict(
                templateId=char["template_id"],
                archetype=char["archetype_id"],
                sheet=json.loads(char["sheet_json"]) if char["sheet_json"] else {},
                binding=json.loads(char["binding_json"])
                if char["binding_json"]
                else {},
            )
            if char
            else {},
            world=x.pack.world,
            assets=x.pack.assets,
        )
    )


def validate(schema, data):
    props = schema["properties"]
    check(set(schema.get("required", ())) <= data.keys() <= props.keys())
    for k, v in data.items():
        check(
            type(v)
            is {"text": str, "handle": str, "boolean": bool, "integer": int}[props[k]]
        )
        if isinstance(v, str):
            plain(v, 200)
    return data


def effects(pack, items):
    changes = {}
    for e in items:
        spec = pack.capabilities.get(e["id"])
        check(spec and e["v"] == spec.v and set(e) == {"id", "v", "op", "args"})
        op = spec.descriptor.get("effects", {}).get(e["op"])
        check(op)
        validated = validate(op["input"], e["args"])
        if not op.get("hook"):
            changes[op["fact"]] = validated[op["value"]]
    return changes


def offers(x, sid, session):
    from .projection import allowed, knowledge, policy

    row = x.row
    if row["phase"] != "reading" or not x.one(
        """SELECT 1 FROM receipts r JOIN members m
        ON r.instance_id=m.instance_id AND r.seat=m.id WHERE r.instance_id=:i AND r.seat=:s
        AND cursor=:f AND status='active'""",
        s=sid,
        f=row["frontier"],
    ):
        return {}
    result = {}
    ctx = reader_context(x, sid) if getattr(x.pack.hooks, "offer", None) else None
    for spec in x.pack.capabilities.values():
        d = spec.descriptor
        if d.get("requires") not in knowledge(x, sid) | {None}:
            continue
        offered = None
        if ctx is not None:
            offered = x.pack.hooks.offer(ctx, spec)
            if not offered:
                continue
        if not allowed(
            x,
            sid,
            [
                d["slots"],
                d.get("content", {}),
                d.get("options", ()),
                offered if isinstance(offered, (list, tuple, dict)) else (),
            ],
        ):
            continue
        handle = opaque(
            x, sid, session, x.pack.pins["book_digest"], spec.id, spec.v, policy(x, sid)
        )
        result[handle] = (spec, offered)
    return result


def options(x, sid, handle, d, custom_options=None):
    source = d.get("options", ()) if custom_options is None else custom_options
    out = []
    for option in source:
        item = dict(label=option["label"], handle=opaque(x, sid, handle, option["id"]))
        if "group" in option:
            item["group"] = option["group"]
        if "angle" in option:
            item["angle"] = opaque(x, sid, handle, option["angle"])
        if "caption" in option:
            item["caption"] = option["caption"]
        out.append(item)
    return out


def canonical(x, sid, handle, d, schema, values, custom_options=None):
    data = dict(validate(schema, values))
    pool = list(d.get("options", ())) + list(custom_options or ())
    ids = []
    for o in pool:
        if "id" in o:
            ids.append(o["id"])
        if "angle" in o:
            ids.append(o["angle"])
    for key, value in data.items():
        if schema["properties"][key] == "handle":
            matches = [oid for oid in ids if opaque(x, sid, handle, oid) == value]
            if not matches:
                raise Error()
            data[key] = matches[0]
    return data


def slots(x, sid, session):
    out = []
    for h, (spec, offered) in offers(x, sid, session).items():
        d = spec.descriptor
        if isinstance(offered, (list, tuple)):
            allowed_names = {s["name"] for s in d["slots"]}
            for item in offered:
                check(item["slot"] in allowed_names)
                entry = dict(
                    slot=item["slot"],
                    component=item["component"],
                    label=item.get("label", ""),
                    handle=h,
                )
                for extra_key in ("text", "badges", "items", "meta", "audio", "tone"):
                    if extra_key in item:
                        entry[extra_key] = item[extra_key]
                entry["options"] = options(x, sid, h, d, item.get("options"))
                out.append(entry)
        else:
            for s in d["slots"]:
                out.append(
                    dict(
                        asdict(SlotModel(s["name"], s["component"], s["label"], h)),
                        options=options(x, sid, h, d),
                    )
                )
    return out


def hook_media_allowed(x, sid, aid):
    if not getattr(x.pack.hooks, "media_allowed", None):
        return False
    ctx = reader_context(x, sid)
    return bool(x.pack.hooks.media_allowed(ctx, aid))


def _resolve_frame_media(x, m, snap, policy_rev, frame):
    from .projection import media_allowed

    if not frame:
        return None
    out = dict(frame)
    for key in ("asset",):
        aid = out.pop(key, None)
        if aid and aid in x.pack.assets:
            asset = x.pack.assets[aid]
            if asset["public"]:
                out["url"] = "/api/v1/public/" + asset["sha256"]
            elif media_allowed(x, m["id"], aid):
                token = auth.grant(
                    x.c,
                    x.key,
                    m["principal_id"],
                    m["id"],
                    x.row,
                    aid,
                    policy_rev,
                    snap["position"],
                )
                out["url"] = "/api/v1/media/" + token
    if "layers" in out:
        resolved = []
        for layer in out["layers"]:
            entry = dict(layer)
            aid = entry.pop("asset", None)
            if aid and aid in x.pack.assets:
                asset = x.pack.assets[aid]
                if asset["public"]:
                    entry["url"] = "/api/v1/public/" + asset["sha256"]
                elif media_allowed(x, m["id"], aid):
                    token = auth.grant(
                        x.c,
                        x.key,
                        m["principal_id"],
                        m["id"],
                        x.row,
                        aid,
                        policy_rev,
                        snap["position"],
                    )
                    entry["url"] = "/api/v1/media/" + token
            resolved.append(entry)
        out["layers"] = resolved
    return out


def dispatch(x, sid, session, handle, op, b, member=None):
    from .intents import mutate
    from .projection import allowed, cursor, policy

    entry = offers(x, sid, session).get(handle)
    if not entry:
        raise Error()
    spec, offered = entry
    d = spec.descriptor
    custom_options = []
    if isinstance(offered, (list, tuple)):
        for item in offered:
            custom_options.extend(item.get("options", ()))
    if op == "read" and "read" in d:
        check(int(b["rev"]) == x.row["rev"], 409, "refresh")
        data = canonical(
            x,
            sid,
            handle,
            d,
            d["read"]["input"],
            {k: v for k, v in b.items() if k != "rev"},
            custom_options or None,
        )
        pol = policy(x, sid)
        if getattr(x.pack.hooks, "read", None):
            ctx = reader_context(x, sid)
            raw = x.pack.hooks.read(ctx, spec, freeze(data))
            check(isinstance(raw, dict))
            check(allowed(x, sid, raw), 404, "not_found")
            snap = cursor(x, sid)
            frame = (
                _resolve_frame_media(x, member, snap, pol, raw.get("frame"))
                if member and snap
                else raw.get("frame")
            )
            return dict(
                title=raw.get("title", ""),
                caption=raw.get("caption", ""),
                notice=raw.get("notice", ""),
                frame=frame,
                rev=x.row["rev"],
                policyRev=pol,
                options=options(x, sid, handle, d, raw.get("options", custom_options or None)),
                angles=options(x, sid, handle, d, raw.get("angles", ())),
                entities=list(raw.get("entities", ())),
            )
        output = {k: v for k, v in d["content"].items() if k in ("title", "caption")}
        for item in d.get("options", ()):
            if item["id"] == data.get("target") and "caption" in item:
                output["caption"] = item["caption"]
        return dict(
            output,
            rev=x.row["rev"],
            policyRev=pol,
            options=options(x, sid, handle, d),
            entities=[],
        )
    if op == "intents" and "intent" in d:
        data = canonical(x, sid, handle, d, d["intent"], b["input"], custom_options or None)
        return mutate(x, sid, b, cap=dict(id=spec.id, v=spec.v, input=data))
    raise Error()
