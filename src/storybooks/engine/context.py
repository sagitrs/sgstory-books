from dataclasses import dataclass

from ..platform.ports import dump, now
from .contracts import BookPack


@dataclass
class Context:
    c: object
    id: str
    pack: BookPack
    key: bytes

    def sql(self, stmt, **values):
        return self.c.execute(stmt, dict(i=self.id, **values))

    def one(self, stmt, **values):
        return self.sql(stmt, **values).fetchone()

    @property
    def row(self):
        return self.one("SELECT * FROM book_instances WHERE id=:i")

    def players(self):
        return [
            r[0]
            for r in self.sql(
                "SELECT id FROM members WHERE instance_id=:i AND role='player' AND status!='left' ORDER BY id"
            )
        ]

    def event(self, kind, data, seat=None, beat=None):
        return self.sql(
            """INSERT INTO events SELECT :i,coalesce(max(seq),0)+1,:beat,:seat,:kind,:data,:ts
            FROM events WHERE instance_id=:i RETURNING seq""",
            kind=kind,
            seat=seat,
            beat=beat,
            data=dump(data),
            ts=now(),
        ).fetchone()[0]
