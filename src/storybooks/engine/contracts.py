from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Protocol


class Frozen(dict):
    def _immutable(self, *args, **kwargs):
        raise TypeError("immutable build")

    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = (
        __ior__
    ) = _immutable


def freeze(data):
    if isinstance(data, dict):
        return Frozen({k: freeze(v) for k, v in data.items()})
    if isinstance(data, (list, tuple)):
        return tuple(map(freeze, data))
    return data


def digest(root):
    h = sha256()
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix()):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path.is_symlink():
            raise ValueError("symlink in build")
        if not path.is_file():
            continue
        name = path.relative_to(root).as_posix().encode()
        h.update(len(name).to_bytes(8, "big") + name)
        h.update(path.stat().st_size.to_bytes(8, "big"))
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                h.update(chunk)
    return h.hexdigest()


class Ruleset(Protocol):
    def describe(self, policy): ...
    def validate(self, draft, draws, constraints): ...
    def resolve(self, check, sheet, draws): ...
    def apply(self, sheet, patch): ...
    def display(self, sheet): ...


class BookHooks(Protocol):
    def bind(self, cast, archetypes, choices): ...
    def seed(self, bundles, draws): ...
    def validate(self, snapshot, effect): ...
    def reduce(self, snapshot, event, rolls): ...
    def permits(self, fragment, known, restricted): ...


@dataclass(frozen=True)
class CapabilitySpec:
    id: str
    v: int
    descriptor: dict


@dataclass(frozen=True)
class SlotModel:
    slot: str
    component: str
    label: str
    handle: str


@dataclass(frozen=True)
class PatchSet:
    effects: dict


@dataclass(frozen=True)
class StartBundle:
    seat_id: str
    character_id: str
    sheet: dict
    binding: dict
    initial_location: str
    inventory_instances: tuple


@dataclass(frozen=True)
class EditionManifest:
    edition_id: str
    content: dict
    allow_download: bool


@dataclass(frozen=True)
class ProjectionResult:
    data: dict
    policy_rev: int


@dataclass(frozen=True)
class BookPack:
    root: Path
    pins: dict
    manifest: dict
    cast: dict
    world: dict
    assets: dict
    capabilities: dict
    system: Ruleset
    attribution: str
    manual: bytes
    components: tuple
    hooks: BookHooks | None = None
