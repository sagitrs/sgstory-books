import importlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from storybooks.engine.contracts import digest, freeze
from storybooks.platform.ports import sha


@dataclass(frozen=True)
class Release:
    system: object
    descriptor: dict
    digest: str
    manual: bytes


class Registry(dict):
    def register(self, root, system):
        d = json.loads((root / "descriptor.json").read_text())
        key = (d["id"], d["version"])
        manual = (root / "keeper/AGENTS.md").read_bytes()
        if (
            root.name != key[0]
            or key in self
            or not re.fullmatch(r"\d+\.\d+\.\d+", key[1])
            or not manual.decode().strip()
            or not all(
                callable(getattr(system, k, None))
                for k in ("validate", "describe", "resolve", "apply", "display")
            )
        ):
            raise ValueError("invalid ruleset")
        build = digest(root)
        if hasattr(system, "percentile"):
            build = sha([build, sha(Path(system.percentile.__file__).read_bytes())])
        self[key] = Release(system, freeze(d), build, manual)


def discover():
    result = Registry()
    for path in sorted(Path(__file__).parent.glob("*/descriptor.json")):
        mod = importlib.import_module(f".{path.parent.name}.ruleset", __package__)
        result.register(path.parent, mod)
    return result
