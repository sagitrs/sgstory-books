import hmac
import secrets

from .ports import Error, check, dump, now, sha, uid


def guest(c, recovery=None, remember=False):
    result = {}
    if recovery is None:
        principal = uid()
        key = None
        if remember:
            result["recovery"] = secrets.token_urlsafe(32)
            key = sha(result["recovery"])
        c.execute(
            "INSERT INTO principals(id,recovery,created) VALUES(?,?,?)",
            (principal, key, now()),
        )
    else:
        row = c.execute(
            "SELECT id FROM principals WHERE recovery=?", (sha(recovery),)
        ).fetchone()
        check(row, 401, "invalid_session")
        principal = row[0]
    token = secrets.token_urlsafe(32)
    c.execute(
        "INSERT INTO sessions VALUES(?,?,?)", (sha(token), principal, now() + 7 * 86400)
    )
    return dict(result, token=token, principal=principal)


def session(c, token):
    p = c.execute(
        "SELECT p.* FROM principals p JOIN sessions s ON s.principal=p.id WHERE token=? AND expires>?",
        (sha(token), now()),
    ).fetchone()
    check(p, 401, "invalid_session")
    return p


def mint(c, account, agent, instance=None, ttl=900):
    token = secrets.token_urlsafe(32)
    binding = (
        ("control", None, None, None)
        if instance is None
        else ("room", instance["table_id"], instance["generation"], instance["id"])
    )
    c.execute(
        "INSERT INTO agent_tokens VALUES(?,?,?,?,?,?,?,?,0)",
        (sha(token), account, agent, *binding, now() + ttl),
    )
    return token


def revoke(c, instance_id):
    c.execute("UPDATE agent_tokens SET revoked=1 WHERE instance_id=?", (instance_id,))
    c.execute("DELETE FROM media_grants WHERE instance_id=?", (instance_id,))


def agent_token(c, token):
    a = c.execute(
        "SELECT * FROM agent_tokens WHERE token=? AND expires>? AND revoked=0",
        (sha(token), now()),
    ).fetchone()
    check(a, 403, "invalid_scope")
    return a


def agent(c, token, scope, instance=None):
    a = agent_token(c, token)
    check(a["scope"] == scope, 403, "invalid_scope")
    if scope == "room":
        check(
            instance
            and all(a[k] == instance[k] for k in ("table_id", "generation"))
            and a["instance_id"] == instance["id"]
            and instance["phase"] == "reading"
            and assigned(c, instance, a),
            403,
            "invalid_scope",
        )
    return a


def assigned(c, i, a):
    return c.execute(
        """SELECT 1 FROM members WHERE instance_id=? AND role='keeper'
        AND agent_id=? AND principal_id=? AND status='active'""",
        (i["id"], a["agent"], a["account"]),
    ).fetchone()


def sign(key, row):
    return hmac.digest(key, dump(list(row)).encode(), "sha256").hex()


def grant(c, key, principal, seat, i, asset, policy, cursor):
    row = (
        uid(),
        principal,
        seat,
        i["id"],
        i["generation"],
        asset,
        policy,
        cursor,
        now() + 120,
    )
    c.execute("DELETE FROM media_grants WHERE expires<=?", (now(),))
    c.execute("INSERT INTO media_grants VALUES(?,?,?,?,?,?,?,?,?)", row)
    return row[0] + sign(key, row)


def media(c, key, principal, token):
    if not token.isascii() or len(token) != 96:
        raise Error()
    row = c.execute(
        "SELECT * FROM media_grants WHERE nonce=? AND principal=? AND expires>?",
        (token[:32], principal, now()),
    ).fetchone()
    if not row or not hmac.compare_digest(sign(key, row), token[32:]):
        raise Error()
    return row
