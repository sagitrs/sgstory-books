import json
import re
import secrets

from . import auth
from .ports import Error, check, dump, now, plain, uid

PREGAME = ("cover", "synopsis", "casting")


def current(c, code=None, iid=None):
    row = c.execute(
        """SELECT i.*,t.code,t.title,t.mode,t.rev AS table_rev FROM tables t
        JOIN book_instances i ON i.table_id=t.id AND i.generation=t.generation
        WHERE t.status='open' AND (t.code=? OR i.id=?)""",
        (code, iid),
    ).fetchone()
    if not row:
        raise Error()
    return row


def card(i):
    return dict(
        code=i["code"],
        title=i["title"],
        instanceId=i["id"],
        bookId=i["book_id"],
        generation=i["generation"],
        phase=i["phase"],
        rev=i["table_rev"],
    )


def member(c, i, principal, seat=None):
    m = c.execute(
        """SELECT * FROM members WHERE instance_id=? AND principal_id=? AND agent_id IS NULL
        AND status!='left' AND (? IS NULL OR id=?)""",
        (i["id"], principal, seat, seat),
    ).fetchone()
    if not m:
        raise Error()
    return m


def allocate(c, table, generation, pins):
    iid = uid()
    c.execute(
        "UPDATE tables SET generation=?,rev=rev+1 WHERE id=?", (generation, table)
    )
    c.execute(
        """INSERT INTO book_instances(id,table_id,generation,book_id,book_version,book_digest,
        ruleset_id,ruleset_version,ruleset_digest,contract_version,manual_digest,phase,created_at)
        VALUES(:id,:t,:g,:book_id,:book_version,:book_digest,:ruleset_id,:ruleset_version,:ruleset_digest,
        :contract_version,:manual_digest,'cover',:ts)""",
        dict(pins, id=iid, t=table, g=generation, ts=now()),
    )
    return current(c, iid=iid)


def create(c, title, pins, code=None, allowed=None):
    tid = uid()
    mode = "preset" if code else "open"
    code = code or secrets.token_hex(4).upper()
    check(re.fullmatch("[A-Z0-9_-]{3,32}", code))
    c.execute(
        "INSERT INTO tables VALUES(?,?,?,?,?,0,1,?)",
        (tid, code, plain(title), mode, "open", now()),
    )
    if allowed:
        c.execute("INSERT INTO presets VALUES(?,?)", (tid, dump(allowed)))
    return allocate(c, tid, 1, pins)


def join(c, i, principal, b, limit):
    check(i["phase"] in PREGAME, 409, "started")
    role = b.get("role", "player")
    check(role in ("player", "keeper"))
    members = c.execute(
        "SELECT * FROM members WHERE instance_id=? AND status!='left'", (i["id"],)
    ).fetchall()
    check(
        not any(m["principal_id"] == principal for m in members), 409, "already_joined"
    )
    if role == "keeper":
        invite = c.execute(
            "SELECT * FROM keeper_invites WHERE instance_id=? AND status='pending'",
            (i["id"],),
        ).fetchone()
        if invite:
            check(
                invite["agent"] is None and invite["id"] == b.get("inviteId"),
                409,
                "reserved",
            )
            c.execute(
                "UPDATE keeper_invites SET status='accepted' WHERE id=?",
                (invite["id"],),
            )
    else:
        check(sum(m["role"] == "player" for m in members) < limit, 409, "full")
    seat = uid()
    c.execute(
        """INSERT INTO members(instance_id,id,principal_id,display_name,role,host,status,joined_at)
      VALUES(?,?,?,?,?,?,'active',?)""",
        (
            i["id"],
            seat,
            principal,
            plain(b["displayName"], 24),
            role,
            int(not members),
            now(),
        ),
    )
    return dict(seat=seat, host=not members)


def bump(c, i):
    c.execute("UPDATE tables SET rev=rev+1 WHERE id=?", (i["table_id"],))
    c.execute(
        "UPDATE book_instances SET rev=rev+1 WHERE id=? AND phase NOT IN ('bound','abandoned')",
        (i["id"],),
    )


def replace(c, i, pins, operator, abandon=False, pregame_switch=False):
    check(
        i["mode"] != "preset" or operator or (pregame_switch and i["phase"] in PREGAME),
        403,
        "operator_required",
    )
    check(
        i["phase"] in (*PREGAME, "bound")
        or (operator and abandon and i["phase"] == "reading"),
        409,
        "unfinished",
    )
    allowed = c.execute(
        "SELECT allowed FROM presets WHERE table_id=?", (i["table_id"],)
    ).fetchone()
    check(not allowed or pins["book_id"] in json.loads(allowed[0]), 403, "unavailable")
    retire(c, i)
    return allocate(c, i["table_id"], i["generation"] + 1, pins)


def retire(c, i):
    if i["phase"] != "bound":
        c.execute(
            "UPDATE book_instances SET phase='abandoned',turn_state=NULL,epoch=epoch+1,active_intent_id=NULL WHERE id=?",
            (i["id"],),
        )
    auth.revoke(c, i["id"])
    c.execute(
        "UPDATE keeper_invites SET status='cancelled' WHERE instance_id=? AND status='pending'",
        (i["id"],),
    )
    c.execute(
        "UPDATE commands SET status='cancelled' WHERE instance_id=? AND status='pending'",
        (i["id"],),
    )
    c.execute(
        "UPDATE intents SET status='withdrawn' WHERE instance_id=? AND status IN ('active','review','queued','yielded','rejected')",
        (i["id"],),
    )
