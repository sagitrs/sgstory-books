import hashlib
import hmac
from pathlib import Path

from .ports import Error, check


def safe(root, path):
    root = Path(root).resolve()
    parts = Path(path).parts
    check(
        parts
        and not Path(path).is_absolute()
        and ".." not in parts
        and "\\" not in path,
        404,
        "not_found",
    )
    p = root
    for part in parts:
        p = p / part
        if p.is_symlink():
            raise Error()
    if not p.is_file() or not p.resolve().is_relative_to(root):
        raise Error()
    return p


def verified(root, item):
    path = safe(root, item["path"])
    with path.open("rb") as f:
        if not hmac.compare_digest(
            hashlib.file_digest(f, "sha256").hexdigest(), item["sha256"]
        ):
            raise Error()
    return path, item["mime"]
