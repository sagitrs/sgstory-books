"""Transport-neutral types shared with service implementations."""

import hashlib
import json
import secrets
import time
from typing import Protocol


def uid():
    return secrets.token_hex(16)


def now():
    return int(time.time())


def dump(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def sha(value):
    return hashlib.sha256(
        value if isinstance(value, bytes) else dump(value).encode()
    ).hexdigest()


class Error(Exception):
    def __init__(self, status=404, code="not_found", **details):
        self.status = status
        self.body = dict(code=code, **details)
        super().__init__(code)


def check(condition, status=422, code="invalid", **details):
    if not condition:
        raise Error(status, code, **details)


def plain(value, limit=100):
    check(
        isinstance(value, str)
        and value.strip()
        and len(value) <= limit
        and all(c.isprintable() or c in "\n\t\r" for c in value)
    )
    return value


class Services(Protocol):
    def books(self): ...
    def selection(self, book_id): ...
    def capacity(self, instance): ...
    def public(self, digest): ...
    def shelf(self, c, principal): ...
    def build(self, book_id): ...
    def resolve(self, instance): ...
    def instance(self, c, instance, seat, session, method, path, body, revision): ...
    def keeper(self, c, instance, op, body): ...
    def archive(self, principal, method, path, body): ...
    def media(self, c, instance, grant): ...
    def finalize(self, instance_id): ...
    def seal_due(self): ...
