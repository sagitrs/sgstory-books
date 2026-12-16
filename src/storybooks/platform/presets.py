from . import tables
from .ports import check


def bootstrap(db, service, config):
    with db.writer() as c:
        for item in config:
            code = item["code"].upper()
            allowed = item.get("allowedBooks", [item["bookId"]])
            check(item["bookId"] in allowed)
            for key in allowed:
                service.selection(key)
            if not c.execute("SELECT 1 FROM tables WHERE code=?", (code,)).fetchone():
                tables.create(
                    c,
                    item["title"],
                    service.selection(item["bookId"])[0],
                    code,
                    allowed,
                )
