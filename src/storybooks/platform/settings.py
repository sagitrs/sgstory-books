import os
import secrets
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


@dataclass(frozen=True)
class Settings:
    host: str = "127.0.0.1"
    port: int = 8765
    db: Path = ROOT / "runtime/game.sqlite"
    asset_key: bytes = field(
        default_factory=lambda: secrets.token_bytes(32), repr=False
    )
    preset_only: bool = False
    multi_table_agent: bool = False
    max_body_bytes: int = 524288
    max_room_probes_per_min: int = 12
    room_token_ttl_sec: int = 900
    book_dirs: tuple = (ROOT / "books", ROOT / "books.local")
    data_dir: Path = ROOT / "runtime"
    web_dir: Path = ROOT / "web"
    default_keeper_account: str = ""
    default_keeper_agent: str = ""

    @classmethod
    def env(cls):
        def get(name, default=""):
            return os.getenv("STORYBOOKS_" + name, default)

        def paths(key):
            return tuple(Path(p) for p in get(key).split(os.pathsep) if p)

        data = Path(get("DATA_DIR", cls.data_dir))
        host = get("HOST", cls.host)
        key = get("ASSET_KEY")
        if not key and host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError("STORYBOOKS_ASSET_KEY required")
        return cls(
            host,
            int(get("PORT", cls.port)),
            Path(get("DB", data / "game.sqlite")),
            key.encode() or secrets.token_bytes(32),
            get("PRESET_ONLY").lower() in ("1", "true", "yes"),
            get("MULTI_TABLE_AGENT").lower() in ("1", "true", "yes"),
            int(get("MAX_BODY_BYTES", 524288)),
            int(get("MAX_ROOM_PROBES_PER_MIN", 12)),
            int(get("ROOM_TOKEN_TTL_SEC", 900)),
            tuple(
                dict.fromkeys(
                    p.resolve()
                    for p in (paths("BOOK_DIRS") or cls.book_dirs)
                    + paths("EXTRA_BOOK_DIRS")
                )
            ),
            data,
            Path(get("WEB_DIR", cls.web_dir)),
            get("DEFAULT_KEEPER_ACCOUNT", ""),
            get("DEFAULT_KEEPER_AGENT", ""),
        )
