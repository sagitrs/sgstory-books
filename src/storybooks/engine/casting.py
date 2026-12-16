import json

from ..platform.ports import Error, check, dump, now, sha, uid


def descriptor(x):
    return x.pack.system.describe("pregen_only")


def blockers(x):
    issues = []

    def issue(code, message):
        issues.append(dict(code=code, message=message))

    members = x.sql(
        "SELECT * FROM members WHERE instance_id=:i AND status!='left'"
    ).fetchall()
    if not any(
        m["role"] == "keeper" and m["ready"] and m["status"] == "active"
        for m in members
    ):
        issue("keeper", "请等待守秘人入席并准备。")
    limits = x.pack.manifest["public"]["players"]
    if not limits["min"] <= len(x.players()) <= limits["max"]:
        issue("count", "玩家人数不符合本书要求。")
    tags = set()
    for m in members:
        if m["role"] == "keeper":
            continue
        char = x.one(
            "SELECT binding_json FROM characters WHERE instance_id=:i AND seat_id=:s AND status='locked'",
            s=m["id"],
        )
        if not char:
            issue("lock", "仍有席位未确认角色。")
        else:
            tags.update(json.loads(char[0]).get("tags", []))
        if not m["ready"] or m["status"] != "active":
            issue("ready", "仍有玩家未准备。")
    if not set(x.pack.manifest.get("constraints", {}).get("requiredTags", ())) <= tags:
        issue("tags", "尚未满足角色组合要求。")
    return issues


def roster(x, m):
    cards = []
    for k, v in x.pack.cast.items():
        card = dict(
            id=k,
            archetypeId=v["archetype"],
            **{
                f: v["public"][f]
                for f in ("name", "occupation", "strengths", "summary", "tagline")
                if f in v["public"]
            },
        )
        if "portrait" in v["public"] and v["public"]["portrait"] in x.pack.assets:
            card["portrait"] = (
                "/api/v1/public/" + x.pack.assets[v["public"]["portrait"]]["sha256"]
            )
        cards.append(card)
    members = [
        dict(r)
        for r in x.sql("""SELECT m.id,display_name,role,ready,host,m.status,c.template_id,c.status AS card
        FROM members m LEFT JOIN characters c ON c.instance_id=m.instance_id AND c.seat_id=m.id
        WHERE m.instance_id=:i AND m.status!='left'""")
    ]
    own = x.one(
        "SELECT id,rev FROM characters WHERE instance_id=:i AND seat_id=:s", s=m["id"]
    )
    invite = x.one(
        "SELECT id FROM keeper_invites WHERE instance_id=:i AND status='pending'"
    )
    return dict(
        cards=cards, members=members, blockers=blockers(x) if m["host"] else [],
        character=dict(own) if own else None, reserved=bool(invite),
        invitation=invite[0] if invite and m["host"] else None,
    )


def take_keeper_seat(x, m):
    """Only an uncommitted host can move to the vacant Keeper seat."""
    check(m["host"] and m["role"] == "player", 403, "host_required")
    check(not x.one(
        "SELECT 1 FROM characters WHERE instance_id=:i AND seat_id=:s", s=m["id"]
    ), 409, "occupied")
    check(not x.one(
        "SELECT 1 FROM keeper_invites WHERE instance_id=:i AND status='pending'"
    ), 409, "reserved")
    x.sql(
        "UPDATE members SET role='keeper',ready=0,rev=rev+1 WHERE instance_id=:i AND id=:s",
        s=m["id"],
    )
    return dict(role="keeper")


def ready(x, m, b):
    check(type(b["ready"]) is bool)
    if b["ready"] and m["role"] != "keeper":
        check(
            x.one(
                "SELECT 1 FROM characters WHERE instance_id=:i AND seat_id=:s AND status='locked'",
                s=m["id"],
            ),
            409,
            "lock_required",
        )
    x.sql(
        "UPDATE members SET ready=:r,rev=rev+1 WHERE instance_id=:i AND id=:s",
        r=b["ready"],
        s=m["id"],
    )
    return dict(ready=b["ready"])


def character(x, m, method, path, b, rev):
    sid = m["id"]
    check(m["role"] == "player", 403, "player_required")
    if not path and method == "POST":
        check(
            b["mode"] == "pregen"
            and x.pack.manifest["chargen"]["policy"] != "custom_only",
            422,
            "pregen_only",
        )
        tid = b["templateId"]
        t = x.pack.cast[tid]
        check(b.get("archetypeId", t["archetype"]) == t["archetype"])
        key = uid()
        x.sql(
            """INSERT INTO characters(instance_id,id,seat_id,mode,template_id,archetype_id,exclusive_key,status,descriptor_digest,draft_json)
            VALUES(:i,:k,:s,'pregen',:t,:a,:e,'draft',:h,:d)""",
            k=key,
            s=sid,
            t=tid,
            a=t["archetype"],
            e=t.get("exclusive", tid),
            h=sha(descriptor(x)),
            d=dump({"templateId": tid}),
        )
        return dict(id=key, rev=1, draft=dict(templateId=tid))
    if not path:
        raise Error()
    key = path[0]
    row = x.one(
        "SELECT * FROM characters WHERE instance_id=:i AND id=:k AND seat_id=:s",
        k=key,
        s=sid,
    )
    if not row:
        raise Error()
    result = dict(
        id=key,
        status=row["status"],
        rev=row["rev"],
        draft=json.loads(row["draft_json"]),
    )
    if method == "GET" and len(path) == 1:
        return result
    check(row["rev"] == rev, 409, "revision", rev=row["rev"])
    op = path[1] if len(path) == 2 and method == "POST" else method
    check((row["status"] == "locked") == (op == "unlock"), 409, "locked")
    if op == "DELETE":
        x.sql("DELETE FROM characters WHERE instance_id=:i AND id=:k", k=key)
        return dict(deleted=True)
    if op in ("PATCH", "draws"):
        raise Error(422, "pregen_only")
    if op == "unlock":
        ready(x, m, dict(ready=False))
        x.sql("DELETE FROM claims WHERE instance_id=:i AND character=:k", k=key)
        x.sql(
            """UPDATE characters SET rev=rev+1,status='draft',validation_digest=NULL,sheet_json=NULL,
            binding_json=NULL,locked_at=NULL WHERE instance_id=:i AND id=:k""",
            k=key,
        )
        return dict(rev=rev + 1, status="draft")
    t = x.pack.cast[row["template_id"]]
    sheet = x.pack.system.validate(
        t["sheet"], (), x.pack.manifest.get("constraints", {})
    )
    h = sha(
        [
            x.pack.pins,
            row["descriptor_digest"],
            result["draft"],
            row["archetype_id"],
            sheet,
        ]
    )
    if op == "validate":
        x.sql(
            "UPDATE characters SET rev=rev+1,status='validated',validation_digest=:h WHERE instance_id=:i AND id=:k",
            k=key,
            h=h,
        )
        return dict(
            validationDigest=h, preview=x.pack.system.display(sheet), rev=rev + 1
        )
    if op != "lock":
        raise Error()
    check(
        h == row["validation_digest"] == b["validationDigest"],
        409,
        "validation_required",
    )
    for resource in t.get("claims", ()):
        x.sql("INSERT INTO claims VALUES(:i,:r,:k)", r=resource, k=key)
    x.sql(
        """UPDATE characters SET rev=rev+1,status='locked',sheet_json=:d,binding_json=:b,locked_at=:ts
        WHERE instance_id=:i AND id=:k""",
        k=key,
        d=dump(sheet),
        b=dump(t.get("binding", {})),
        ts=now(),
    )
    return dict(rev=rev + 1, status="locked")
