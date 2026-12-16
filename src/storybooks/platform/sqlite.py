import sqlite3
import threading
from contextlib import closing, contextmanager
from pathlib import Path

from .ports import check
from .sse import EventHub


class Database:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.hub = EventHub()
        self.writers = threading.BoundedSemaphore(16)
        with closing(self.connect()) as c:
            c.execute("PRAGMA journal_mode=WAL")
            if not c.execute("PRAGMA user_version").fetchone()[0]:
                ddl = Path(__file__).with_name("schema.sql").read_text()
                c.executescript(
                    "BEGIN IMMEDIATE;" + ddl + "PRAGMA user_version=1;COMMIT;"
                )

    def connect(self):
        c = sqlite3.connect(self.path, isolation_level=None)
        c.row_factory = sqlite3.Row
        for p in ("foreign_keys=ON", "busy_timeout=5000", "cache_size=-512"):
            c.execute("PRAGMA " + p)
        return c

    @contextmanager
    def transaction(self, write=False, notify=True):
        if write:
            check(self.writers.acquire(False), 503, "busy")
        try:
            with closing(self.connect()) as c, c:
                c.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                yield c
            if write and notify:
                self.hub.notify()
        finally:
            if write:
                self.writers.release()

    def writer(self):
        return self.transaction(True)
