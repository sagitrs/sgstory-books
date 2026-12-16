import json
import time

from . import auth, tables
from .ports import Error, check, dump, now, plain, sha, uid


def identity(i):
    result = {
        k: i[k]
        for k in (
            "generation",
            "book_id",
            "book_version",
            "book_digest",
            "ruleset_id",
            "ruleset_version",
            "ruleset_digest",
            "contract_version",
            "manual_digest",
            "epoch",
        )
    }
    return dict(
        result,
        protocol_version=2,
        room=i["code"],
        instance_id=i["id"],
        book_phase=i["phase"],
        phase="in_game"
        if i["phase"] == "reading"
        else "lobby"
        if i["phase"] in tables.PREGAME
        else "closed",
    )


def invite(c, i, b, cancel=None, settings=None):
    check(i["phase"] in tables.PREGAME, 409, "started")
    if cancel:
        check(
            c.execute(
                "UPDATE keeper_invites SET status='cancelled' WHERE instance_id=? AND id=? AND status='pending'",
                (i["id"], cancel),
            ).rowcount,
            409,
            "inactive",
        )
        return dict(status="cancelled")
    check(
        not c.execute(
            "SELECT 1 FROM members WHERE instance_id=? AND role='keeper' AND status!='left'",
            (i["id"],),
        ).fetchone(),
        409,
        "occupied",
    )
    key = uid()
    agent = b.get("agentId")
    account = b.get("accountId")
    if not agent and b.get("mode") == "ai" and settings:
        account = settings.default_keeper_account or None
        agent = settings.default_keeper_agent or None
        check(bool(account and agent), 422, "keeper_not_configured")
    if agent:
        plain(agent)
        plain(account)
    c.execute(
        "INSERT INTO keeper_invites VALUES(?,?,?,?,'pending')",
        (i["id"], key, account, agent),
    )
    return dict(id=key, status="pending")


def snapshot(c, a):
    args = (a["account"], a["agent"])
    invitations = []
    for r in c.execute(
        "SELECT * FROM keeper_invites WHERE account=? AND agent=? AND status='pending'",
        args,
    ):
        invitations.append(
            dict(identity(tables.current(c, iid=r["instance_id"])), id=r["id"])
        )
    assignments = []
    closed = []
    for i in c.execute(
        """SELECT i.*,t.code FROM members m JOIN book_instances i ON i.id=m.instance_id
        JOIN tables t ON i.table_id=t.id WHERE principal_id=? AND agent_id=? AND m.status='active' ORDER BY i.created_at""",
        args,
    ):
        item = identity(i)
        if item["phase"] == "closed":
            closed.append(item)
        else:
            item["pending"] = [
                r[0]
                for r in c.execute(
                    "SELECT id FROM commands WHERE instance_id=? AND status='pending' ORDER BY rowid",
                    (i["id"],),
                )
            ]
            assignments.append(item)
    return dict(
        protocol_version=2,
        account_id=a["account"],
        agent_id=a["agent"],
        invitations=invitations,
        assignments=assignments,
        closed=closed,
    )


def work(db, token, b):
    deadline = time.monotonic() + min(25, max(0, float(b.get("wait", 0))))
    while True:
        serial = db.hub.serial
        with db.transaction() as c:
            a = auth.agent(c, token, "control")
            result = snapshot(c, a)
        cursor = sha(result)
        changed = b.get("cursor") != cursor
        remaining = deadline - time.monotonic()
        if changed or remaining <= 0:
            return dict(result, cursor=cursor, changed=changed)
        db.hub.wait(serial, remaining)


def respond(c, a, key, op, multi):
    r = c.execute(
        "SELECT * FROM keeper_invites WHERE id=? AND account=? AND agent=? AND status='pending'",
        (key, a["account"], a["agent"]),
    ).fetchone()
    if not r:
        raise Error()
    i = tables.current(c, iid=r["instance_id"])
    check(i["phase"] in tables.PREGAME and op in ("accept", "decline"), 409, "inactive")
    if op == "accept":
        check(multi or not snapshot(c, a)["assignments"], 409, "assigned")
        c.execute(
            """INSERT INTO members(instance_id,id,principal_id,display_name,role,agent_id,status,ready,joined_at)
            VALUES(?,?,?,'守秘人','keeper',?,'active',1,?)""",
            (i["id"], uid(), a["account"], a["agent"], now()),
        )
    status = "accepted" if op == "accept" else "declined"
    c.execute("UPDATE keeper_invites SET status=? WHERE id=?", (status, key))
    tables.bump(c, i)
    return dict(identity(i), status=status)


def once(c, i, principal, seat, route, b, fn):
    rid = plain(b["requestId"], 100)
    args = (i["id"], principal, seat, rid)
    h = sha([route, b])
    old = c.execute(
        "SELECT hash,result FROM mutations WHERE instance_id=? AND principal=? AND seat=? AND request_id=?",
        args,
    ).fetchone()
    if old:
        check(old[0] == h, 409, "idempotency_conflict")
        return json.loads(old[1])
    result = fn()
    c.execute("INSERT INTO mutations VALUES(?,?,?,?,?,?)", (*args, h, dump(result)))
    return result


def route(db, settings, service, token, method, path, b):
    if path == ["work"] and method == "GET":
        return work(db, token, b)
    with db.transaction(method == "POST") as c:
        if path[0] == "rooms" and len(path) == 3:
            op = path[2]
            # Authenticate before resolving a room code.
            auth.agent_token(c, token)
            i = tables.current(c, code=path[1])
            control = op in ("recover", "token")
            a = auth.agent(c, token, "control" if control else "room", i)
            check(auth.assigned(c, i, a), 403, "invalid_scope")
            service.resolve(i)
            if control:
                check(
                    method == "POST"
                    and i["generation"] == b["generation"]
                    and i["id"] == b["instance_id"],
                    409,
                    "generation",
                )
            if op == "token":
                check(i["phase"] == "reading", 409, "inactive")
                return dict(
                    identity(i),
                    token=auth.mint(
                        c, a["account"], a["agent"], i, settings.room_token_ttl_sec
                    ),
                    account_id=a["account"],
                    agent_id=a["agent"],
                )
            if method == "GET" and op in ("inbox", "scenario"):
                return dict(
                    service.keeper(c, i, op, b),
                    **identity(i),
                    account_id=a["account"],
                    agent_id=a["agent"],
                )
            if method != "POST" or op not in (
                "recover",
                "roll",
                "publish",
                "reject",
                "mask",
                "notes",
            ):
                raise Error()

            def execute():
                result = service.keeper(c, i, op, b)
                tables.bump(c, i)
                return result

            return once(c, i, a["account"], a["agent"], path, b, execute)
        a = auth.agent(c, token, "control")
        if method == "GET" and path == ["invites"]:
            return dict(invites=snapshot(c, a)["invitations"])
        if method == "POST" and path == ["status"]:
            c.execute(
                "INSERT OR REPLACE INTO agent_status VALUES(?,?,?,?)",
                (a["account"], a["agent"], now(), plain(b["state"])),
            )
            return dict(ok=True)
        if method == "POST" and path[0] == "invites" and len(path) == 3:
            return respond(c, a, path[1], path[2], settings.multi_table_agent)
        raise Error()
