"""Capture positive-schema snapshots. A later policy can only narrow them."""

import json
import unicodedata

from ..platform import auth
from ..platform.ports import check, dump, plain
from . import capabilities, spatial
from .contracts import ProjectionResult, freeze


def knowledge(x, sid):
    return {
        r[0]
        for r in x.sql(
            "SELECT fact FROM knowledge WHERE instance_id=:i AND seat=:s AND revoked IS NULL",
            s=sid,
        )
    }


def restricted(x, sid):
    return {
        r[0]
        for r in x.sql(
            "SELECT subject FROM recognition WHERE instance_id=:i AND seat=:s", s=sid
        )
    }


def policy(x, sid):
    return len(restricted(x, sid))


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            yield from strings(v)
    elif isinstance(value, (tuple, list)):
        for v in value:
            yield from strings(v)


def normalize(s):
    return "".join(unicodedata.normalize("NFKC", s).casefold().split())


def allowed(x, sid, data, refs=(), known=None):
    if known is None:
        known = knowledge(x, sid)
    denied = restricted(x, sid)
    if any(
        r in denied or r not in known | set(x.pack.world.get("subjects", {}))
        for r in refs
    ):
        return False
    if x.pack.hooks and not x.pack.hooks.permits(
        freeze(data), frozenset(known), frozenset(denied)
    ):
        return False
    text = normalize(" ".join(strings(data)))
    for field, blocked in [
        ("secrets", lambda k: k not in known),
        ("subjects", lambda k: k in denied),
    ]:
        if any(
            blocked(k) and any(normalize(a) in text for a in aliases)
            for k, aliases in x.pack.world.get(field, {}).items()
        ):
            return False
    return True


def guard(x, sid, data, refs=()):
    check(allowed(x, sid, data, refs), 422, "audience_violation")


def frame_assets(frame_data):
    ids = set()
    if not frame_data:
        return ids
    for v in frame_data.get("views", ()):
        if "asset" in v:
            ids.add(v["asset"])
        for layer in v.get("layers", ()):
            if "asset" in layer:
                ids.add(layer["asset"])
    return ids


def media_allowed(x, sid, aid, snap_data=None):
    asset = x.pack.assets[aid]
    if asset.get("subject") in restricted(x, sid):
        return False
    if asset.get("requires") not in knowledge(x, sid) | {None}:
        return False
    if not allowed(x, sid, asset.get("alt", "")):
        return False
    if asset["public"]:
        return True
    if x.one(
        "SELECT 1 FROM unlocks WHERE instance_id=:i AND seat=:s AND asset=:a AND revoked IS NULL",
        s=sid,
        a=aid,
    ):
        return True
    if snap_data is not None and aid in frame_assets(snap_data.get("surfaces", {}).get("frame")):
        return True
    if capabilities.hook_media_allowed(x, sid, aid):
        return True
    return False


def frame(x, sid):
    scene = json.loads(
        x.one("SELECT value FROM world_facts WHERE instance_id=:i AND key='@scene'")[0]
    )
    return spatial.views(x, sid, scene, knowledge(x, sid))


def capture(x, sid, beat, b, position, seq, card, changes):
    entry = None
    if b.get("to", sid) == sid:
        entry = dict(
            kind=b["type"],
            text=plain(b["text"], 8000),
            speaker=plain(b.get("speaker", "守秘人"), 48),
        )
        if "to" in b:
            entry["whisper"] = True
        if card:
            entry["card"] = card
        if "ending" in b:
            entry["ending"] = plain(b["ending"], 2000)
        if "options" in b:
            entry["options"] = [
                dict(
                    label=plain(o["label"]),
                    handle=spatial.opaque(x, sid, beat, o["id"]),
                )
                for o in b["options"]
            ]
        guard(x, sid, entry, b.get("refs", ()))
    char = x.one(
        "SELECT sheet_json,binding_json FROM characters WHERE instance_id=:i AND seat_id=:s",
        s=sid,
    )
    items, placed = [], []
    for key, item, count, location in x.sql(
        """SELECT item_instance,item,count,position FROM inventory
        WHERE instance_id=:i AND seat=:s AND count>0""",
        s=sid,
    ):
        label = x.pack.world["items"][item]["label"]
        if location is None:
            items.append(dict(handle=spatial.opaque(x, sid, key), label=label, count=count))
        else:
            record = dict(label=label, count=count, position=location)
            if allowed(x, sid, record):
                placed.append(record)
    surfaces = dict(
        frame=frame(x, sid),
        sheet=x.pack.system.display(json.loads(char[0])),
        items=items,
        background=json.loads(char[1]).get("background", ""),
        changes=changes,
    )
    if placed:
        surfaces["placedItems"] = placed
    for k, v in list(surfaces.items()):
        if not allowed(x, sid, v):
            if restricted(x, sid):
                del surfaces[k]
            else:
                guard(x, sid, v)
    assets = [
        r[0]
        for r in x.sql(
            "SELECT asset FROM unlocks WHERE instance_id=:i AND seat=:s AND revoked IS NULL",
            s=sid,
        )
        if media_allowed(x, sid, r[0])
    ]
    data = dict(
        surfaces=surfaces,
        assets=assets,
        entry=entry,
        refs=b.get("refs", []),
        known=sorted(knowledge(x, sid)),
    )
    x.sql(
        "INSERT INTO snapshots VALUES(:i,:s,:b,:p,:d,:j)",
        s=sid,
        b=beat,
        p=position,
        d=dump(data),
        j=seq,
    )
    return data


def narrow(x, sid, data):
    known = set(data["known"]) & knowledge(x, sid)
    visible = {
        k: v for k, v in data["surfaces"].items() if allowed(x, sid, v, known=known)
    }
    if data["entry"] and allowed(x, sid, data["entry"], data["refs"], known):
        visible["entry"] = data["entry"]
    return ProjectionResult(visible, policy(x, sid))


def cursor(x, sid):
    return x.one(
        """SELECT s.* FROM snapshots s JOIN receipts r USING(instance_id,seat)
        WHERE s.instance_id=:i AND s.seat=:s AND position=cursor""",
        s=sid,
    )


def journal(x, sid, ceiling, limit=-1):
    rows = x.sql(
        """SELECT e.*,s.data FROM events e LEFT JOIN snapshots s ON e.instance_id=s.instance_id
        AND s.beat=e.beat AND s.seat=:s WHERE e.instance_id=:i AND seq<=:high
        AND (s.data IS NOT NULL OR e.actor=:s) ORDER BY seq DESC LIMIT :n""",
        s=sid,
        high=ceiling,
        n=limit,
    )
    for r in rows:
        if r["data"]:
            visible = narrow(x, sid, json.loads(r["data"])).data
            entry = visible.get("entry")
            if not entry:
                continue
            entry = dict(entry)
            if "options" in entry:
                entry["options"] = [o["label"] for o in entry["options"]]
            if "frame" in visible:
                entry["scene"] = visible["frame"]["scene"]
            if visible.get("changes"):
                entry["changes"] = visible["changes"]
        elif r["kind"] in (
            "action",
            "respond",
            "choose",
            "interject",
            "propose",
            "reject",
        ):
            text = json.loads(r["payload"]).get("text", "")
            if not allowed(x, sid, text):
                continue
            entry = dict(
                kind=r["kind"],
                text=text,
                speaker="我" if r["kind"] != "reject" else "守秘人",
            )
        else:
            continue
        yield dict(entry, created=r["created"], origin="live")


def _attach_frame_urls(x, m, snap, policy_rev, frame_data, snap_data):
    if not frame_data:
        return frame_data
    out = dict(frame_data)
    views = []
    for v in frame_data.get("views", ()):
        ve = dict(v)
        aid = ve.pop("asset", None)
        if aid and aid in x.pack.assets:
            asset = x.pack.assets[aid]
            if asset["public"]:
                ve["url"] = "/api/v1/public/" + asset["sha256"]
            elif media_allowed(x, m["id"], aid, snap_data):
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
                ve["url"] = "/api/v1/media/" + token
            ve.setdefault("alt", asset.get("alt", ""))
        if "layers" in ve:
            layers = []
            for layer in ve["layers"]:
                le = dict(layer)
                laid = le.pop("asset", None)
                if laid and laid in x.pack.assets:
                    lasset = x.pack.assets[laid]
                    if lasset["public"]:
                        le["url"] = "/api/v1/public/" + lasset["sha256"]
                    elif media_allowed(x, m["id"], laid, snap_data):
                        token = auth.grant(
                            x.c,
                            x.key,
                            m["principal_id"],
                            m["id"],
                            x.row,
                            laid,
                            policy_rev,
                            snap["position"],
                        )
                        le["url"] = "/api/v1/media/" + token
                layers.append(le)
            ve["layers"] = layers
        # Grants rotate on every read. Compare only fully authorized views,
        # including masks and all layers, without exposing asset identifiers.
        if "url" in ve and all(
            "asset" not in source or "url" in projected
            for source, projected in zip(v.get("layers", ()), ve.get("layers", ()))
        ):
            ve["paintKey"] = spatial.opaque(x, m["id"], policy_rev, v)
        views.append(ve)
    out["views"] = views
    return out


def opening(x, sid):
    """Re-check public identities and the reader's first released snapshot."""
    cast = []
    denied = restricted(x, sid)
    for seat, template, binding, player in x.sql(
        """SELECT m.id,c.template_id,c.binding_json,m.display_name FROM members m
        JOIN characters c ON c.instance_id=m.instance_id AND c.seat_id=m.id
        WHERE m.instance_id=:i AND m.role='player' AND m.status!='left'
        AND c.status='locked' ORDER BY m.id"""
    ):
        public = x.pack.cast.get(template, {}).get("public", {})
        card = {
            k: public[k]
            for k in ("name", "occupation", "summary", "tagline")
            if isinstance(public.get(k), str)
        }
        subject = json.loads(binding).get("subject")
        if not card.get("name") or template in denied or (isinstance(subject, str) and subject in denied):
            continue
        aid = public.get("portrait")
        asset = x.pack.assets.get(aid)
        if asset and asset["public"] and media_allowed(x, sid, aid):
            card["portrait"] = "/api/v1/public/" + asset["sha256"]
        strengths = public.get("strengths", ())
        if isinstance(strengths, (list, tuple)) and strengths and allowed(x, sid, strengths):
            card["strengths"] = [v for v in strengths if isinstance(v, str)][:2]
        if seat != sid and allowed(x, sid, player):
            card["displayName"] = player
        if allowed(x, sid, card):
            cast.append(dict(card, self=seat == sid))
    result = dict(cast=cast)
    first = x.one(
        "SELECT data FROM snapshots WHERE instance_id=:i AND seat=:s ORDER BY position LIMIT 1",
        s=sid,
    )
    scene = ""
    if first:
        visible = narrow(x, sid, json.loads(first[0])).data
        entry = visible.get("entry")
        scene = visible.get("frame", {}).get("scene", "")
        # Keep private lines, choices and pending interactions in the live stage.
        if entry and not entry.get("whisper") and entry["kind"] in ("narration", "dialogue"):
            intro = dict(
                scene=scene,
                speaker=entry["speaker"],
                text=entry["text"],
            )
            if allowed(x, sid, intro):
                result["intro"] = intro
    if "intro" not in result:
        synopsis = x.pack.manifest["public"].get("synopsis", "")
        text = synopsis[:160] if isinstance(synopsis, str) and allowed(x, sid, synopsis) else ""
        result["intro"] = dict(scene=scene, text=text)
    return result


def state(x, m, session):
    from .catalog import synopsis

    sid = m["id"]
    row = x.row
    result = dict(
        phase=row["phase"],
        turnState=row["turn_state"],
        rev=row["rev"],
        worldVersion=row["world_version"],
        policyRev=policy(x, sid),
        generation=row["generation"],
        seat=sid,
        role=m["role"],
        host=bool(m["host"]),
        displayName=m["display_name"],
        book=synopsis(x.pack),
        commands=[],
        slots=[],
    )
    if row["phase"] == "casting":
        from .casting import roster

        result["cast"] = roster(x, m)
    if row["phase"] == "bound":
        edition = x.one(
            """SELECT e.id FROM bound_editions e JOIN edition_grants g ON e.id=g.edition_id
            WHERE e.instance_id=:i AND e.reader_id=:s AND g.principal_id=:p AND g.revoked_at IS NULL""",
            s=sid, p=m["principal_id"],
        )
        if edition:
            result["editionId"] = edition[0]
    if row["ending_json"]:
        ending = json.loads(row["ending_json"])
        if allowed(x, sid, ending):
            result["ending"] = ending
        result["endedAt"] = row["ended_at"]
        result["durationSeconds"] = row["ended_at"] - row["started_at"]
        result["stamps"] = x.pack.manifest.get("stamps", ())
    if m["role"] == "keeper" and row["phase"] == "epilogue":
        result.update(
            signUntil=row["sign_until"],
            closed=bool(m["closed_at"]),
            commands=[] if m["closed_at"] else ["close"],
        )
    if m["role"] != "player" or row["phase"] not in ("reading", "epilogue", "bound"):
        return result
    snap = cursor(x, sid)
    data = json.loads(snap["data"])
    result.update(narrow(x, sid, data).data)
    result["opening"] = opening(x, sid)
    for card in result["opening"]["cast"]:
        if card["self"]:
            result["profile"] = {k: v for k, v in card.items() if k != "self"}
            break
    result.update(
        beatId=snap["beat"],
        cursor=snap["position"],
        journal=list(reversed(list(journal(x, sid, snap["journal_max"], 100)))),
    )
    if snap["position"] < row["frontier"] and row["phase"] != "bound":
        result.update(phase="reading", commands=["continue"])
    elif row["phase"] == "reading" and m["status"] == "active":
        # A separately fenced mask edit changes the live face only. Historical
        # snapshots, including the faces of readers catching up, stay frozen.
        live = frame(x, sid)
        if allowed(x, sid, live, known=set(data["known"]) & knowledge(x, sid)):
            result["frame"] = _attach_frame_urls(
                x, m, snap, result["policyRev"], live, dict(surfaces=dict(frame=live))
            )
        else:
            result.pop("frame", None)
        result["slots"] = capabilities.slots(x, sid, session)
        turn = row["turn_state"]
        if turn == "story":
            result["commands"] = ["continue", "interject", "propose"]
        elif turn == "awaiting_choice" and result.get("entry"):
            result["commands"] = [
                "choose" if result["entry"]["kind"] == "choice" else "respond"
            ]
        elif turn in ("plan", "awaiting_kp"):
            result["commands"] = ["submit", "ack"]
    elif row["phase"] == "epilogue":
        result.update(
            signUntil=row["sign_until"],
            closed=bool(m["closed_at"]),
            commands=[] if m["closed_at"] else ["close"],
        )
    own = x.one(
        """SELECT id,revision,status,reason,payload FROM intents WHERE instance_id=:i AND seat=:s
        AND status IN ('queued','active','review','yielded','rejected')""",
        s=sid,
    )
    if snap["position"] == 1 and not own and x.one(
        "SELECT 1 FROM intents WHERE instance_id=:i AND seat=:s", s=sid
    ):
        # A withdrawn first action still counts as having entered play.
        result["hasActed"] = True
    if own:
        result["intent"] = dict(
            id=own["id"], revision=own["revision"], status=own["status"]
        )
        if "submit" in result["commands"]:
            result["commands"].remove("submit")
            if own["status"] != "active":
                result["commands"] += ["withdraw", "revise", "yield"]
                if own["status"] in ("review", "yielded"):
                    result["commands"].append("reconfirm")
        payload = json.loads(own["payload"])
        for k in ("target", "actionId", "itemHandle"):
            if k in payload and allowed(x, sid, payload[k]):
                result["intent"][k] = payload[k]
        for k, v in [
            ("reason", own["reason"]),
            ("detail", payload.get("detail")),
        ]:
            if v and allowed(x, sid, v):
                result["intent"][k] = v
    if "frame" in result and not any("url" in v for v in result["frame"].get("views", ())):
        result["frame"] = _attach_frame_urls(
            x, m, snap, result["policyRev"], result["frame"], data
        )
    result["media"] = []
    if m["status"] == "active" and row["phase"] in ("reading", "epilogue"):
        for aid in data["assets"]:
            if media_allowed(x, sid, aid, data):
                token = auth.grant(
                    x.c,
                    x.key,
                    m["principal_id"],
                    sid,
                    row,
                    aid,
                    result["policyRev"],
                    snap["position"],
                )
                result["media"].append(
                    dict(
                        url="/api/v1/media/" + token,
                        alt=x.pack.assets[aid].get("alt", ""),
                    )
                )
    return result
