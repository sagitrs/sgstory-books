import argparse
import json
import logging
import threading
from pathlib import Path

from .engine.catalog import Catalog
from .engine.service import Engine
from .platform import auth, presets
from .platform.application import Application
from .platform.http import Server
from .platform.settings import Settings
from .platform.sqlite import Database
from .rulesets.registry import discover


def make_app(settings, catalog=None):
    db = Database(settings.db)
    engine = Engine(db, catalog or Catalog(settings.book_dirs, discover()), settings)
    return Application(settings, db, engine)


def main(argv=None):
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("serve", "validate", "seal-due"):
        commands.add_parser(name)
    commands.add_parser("bootstrap-presets").add_argument("config", type=Path)
    token = commands.add_parser("agent-token")
    token.add_argument("account")
    token.add_argument("agent")
    token.add_argument("--ttl", type=int, default=31536000)
    commands.add_parser("grant-operator").add_argument("principal")
    args = parser.parse_args(argv)
    settings = Settings.env()
    catalog = Catalog(settings.book_dirs, discover())
    if args.command == "validate":
        print(json.dumps([p.pins for p in catalog.releases.values()], indent=2))
        return
    app = make_app(settings, catalog)
    if args.command == "bootstrap-presets":
        presets.bootstrap(app.db, app.service, json.loads(args.config.read_text()))
    elif args.command == "agent-token":
        with app.db.writer() as c:
            print(auth.mint(c, args.account, args.agent, ttl=args.ttl))
    elif args.command == "grant-operator":
        with app.db.writer() as c:
            if not c.execute(
                "UPDATE principals SET operator=1 WHERE id=?", (args.principal,)
            ).rowcount:
                parser.error("unknown principal")
    elif args.command == "seal-due":
        print(app.service.seal_due())
    else:
        stop = threading.Event()

        def finalize():
            while not stop.is_set():
                try:
                    app.service.seal_due()
                except Exception:
                    logging.exception("seal retry")
                stop.wait(30)

        with Server(app) as server:
            threading.Thread(target=finalize, daemon=True).start()
            try:
                server.serve_forever()
            finally:
                stop.set()


if __name__ == "__main__":
    main()
