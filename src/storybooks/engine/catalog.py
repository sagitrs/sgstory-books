import importlib.util
import json
import re
import sys

from ..platform.assets import safe, verified
from ..platform.ports import Error, check, sha
from ..platform.settings import ROOT
from .contracts import BookPack, CapabilitySpec, digest, freeze

SLOTS = {
    "stage-top-bar",
    "viewport-action",
    "inspector-modal",
    "drawer-tab",
    "entry-transform",
    "ambient-chrome",
}


def compose(*parts):
    result = bytearray()
    for name, part in zip(("Platform", "Ruleset", "Book"), parts, strict=True):
        check(part.decode("utf8").strip())
        result.extend(f"## {name} [{len(part)} bytes]\n".encode() + part + b"\n\n")
    return bytes(result), tuple(map(sha, parts))


def slug(s):
    check(re.fullmatch("[a-z][a-z0-9_-]{0,63}", s))
    return s


def schema(s):
    check(
        set(s) <= {"properties", "required"}
        and set(s.get("required", ())) <= set(s["properties"])
    )
    check(set(s["properties"].values()) <= {"handle", "text", "boolean", "integer"})


def _load_hooks(root, rel, key, build_digest):
    path = safe(root, rel)
    mod_name = f"_storybooks_pack_{key.replace('-', '_')}_{build_digest[:12]}"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    check(spec and spec.loader, 422, "invalid_hooks")
    module = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(mod_name, None)
        raise
    factory = getattr(module, "HOOKS", None)
    if factory is None and callable(getattr(module, "build_hooks", None)):
        factory = module.build_hooks()
    check(factory is not None, 422, "invalid_hooks")
    return factory


def _safe_theme(raw):
    if not raw:
        return {}
    allowed_keys = {
        "binding",
        "cloth",
        "stock",
        "paper",
        "ink",
        "seal",
        "accent",
        "titleFace",
        "bodyFace",
        "uiFace",
    }
    check(isinstance(raw, dict) and set(raw) <= allowed_keys)
    clean = {}
    for k, v in raw.items():
        check(isinstance(v, str) and len(v) <= 32)
        if k in ("cloth", "paper", "ink", "seal", "accent"):
            check(re.fullmatch(r"#[0-9a-fA-F]{6}", v))
        elif k == "binding":
            check(v in ("linen", "cloth", "leather", "paper"))
        elif k == "stock":
            check(v in ("rag", "laid", "wove", "parchment"))
        else:
            check(v in ("song", "hei", "kai", "mono"))
        clean[k] = v
    return clean


def load(root, systems, base, hooks=None):
    def read(path):
        return json.loads(safe(root, path).read_text("utf8"))

    check(not root.is_symlink())
    m = read("book.json")
    key = slug(m["id"])
    check(
        key == root.name
        and m["schema"] == 1
        and re.fullmatch(r"\d+\.\d+\.\d+", m["version"])
    )
    system = systems.get((m["ruleset"]["id"], m["ruleset"]["version"]))
    check(system, 422, "unsupported_system")
    manual, components = compose(
        base, system.manual, safe(root, m["keeper"]).read_bytes()
    )
    credits = m["credits"]
    attribution = safe(root, credits["attribution"]).read_text("utf8")
    check(
        attribution.strip()
        and credits["byline"]
        and credits["licenseLabel"]
        and m["title"]
        and m["public"]["synopsis"]
    )
    check(m["chargen"]["policy"] in ("pregen_only", "pregen_or_custom", "custom_only"))
    if "constraints" in m["chargen"]:
        m["constraints"] = read(m["chargen"]["constraints"])
    cast, world, assets = (read(m[k]) for k in ("cast", "world", "assets"))
    limits = m["public"]["players"]
    check(1 <= limits["min"] <= limits["max"] <= len(cast))
    for aid, item in assets.items():
        slug(aid)
        check(
            type(item["public"]) is bool
            and item["mime"]
            in (
                "text/plain",
                "audio/ogg",
                "image/jpeg",
                "image/webp",
                "image/png",
                "image/svg+xml",
            )
        )
        check(item.get("subject") in set(world.get("subjects", {})) | {None})
        check(item.get("requires") in set(world.get("secrets", {})) | {None})
        verified(root, item)
        check(not item["public"] or not (item.get("requires") or item.get("subject")))
    for field in ("cover", "emblem"):
        if field in m["public"]:
            check(assets[m["public"][field]]["public"])
    if "theme" in m:
        m["theme"] = _safe_theme(m["theme"])
    for tid, t in cast.items():
        slug(tid)
        check(t["public"]["name"] and t["archetype"])
        if "portrait" in t["public"]:
            check(assets[t["public"]["portrait"]]["public"])
        system.system.validate(t["sheet"], (), m.get("constraints", {}))
        binding = t.get("binding", {})
        check(set(binding.get("knowledge", ())) <= world.get("secrets", {}).keys())
        check(set(binding.get("items", ())) <= world.get("items", {}).keys())
        check(set(binding.get("assets", ())) <= assets.keys())
    check(world["opening"] and world["start"] in world["scenes"])
    check(
        world["opening"][-1]["type"] == "decision"
        and not any("ending" in b for b in world["opening"])
    )
    for scene in world["scenes"].values():
        check(scene["default"] in scene["views"])
        for view in scene["views"].values():
            if "asset" in view:
                check(view["asset"] in assets)
            for mask in view.get("masks", ()):
                check(mask["state"] in ("fog", "blur", "cleared", "failed"))
            for obj in view.get("masks", []) + view.get("hotspots", []):
                check(obj["shapes"] and obj["id"])
                for x, y, rx, ry in obj["shapes"]:
                    check(
                        0 <= x <= 100
                        and 0 <= y <= 100
                        and 0 < rx <= 100
                        and 0 < ry <= 100
                    )
    caps = {}
    for entry in m.get("capabilities", []):
        name = slug(entry["id"])
        d = read(f"extensions/{name}/capability.json")
        check(name not in caps and d["id"] == name and d["v"] == entry["v"] == 1)
        check(
            d["phases"] == ["reading"]
            and d["permission"] == "active_reader_at_frontier"
        )
        check(
            [s["name"] for s in d["slots"]] == entry["slots"]
            and set(entry["slots"]) <= SLOTS
        )
        for s in d["slots"]:
            check(s["component"] and s["label"])
        options = d.get("options", ())
        check(len({o["id"] for o in options}) == len(options))
        for o in options:
            check(
                o.keys() <= {"id", "label", "caption"}
                and isinstance(o["label"], str)
                and isinstance(o.get("caption", ""), str)
            )
        if "requires" in d:
            check(d["requires"] in world.get("secrets", {}))
        if "read" in d:
            schema(d["read"]["input"])
            check(d["read"]["output"] == "inspection.v1")
            check(
                d["content"].keys() <= {"title", "caption"}
                and all(isinstance(v, str) for v in d["content"].values())
            )
        if "intent" in d:
            schema(d["intent"])
        for op in d.get("effects", {}).values():
            schema(op["input"])
            if op.get("hook"):
                check(bool(m.get("hooks") or hooks))
            else:
                check(
                    op["fact"] in world["facts"]
                    and op["value"] in op["input"]["properties"]
                )
        caps[name] = CapabilitySpec(name, 1, freeze(d))
    build_digest = digest(root)
    if hooks is None and "hooks" in m:
        hooks = _load_hooks(root, m["hooks"], key, build_digest)
    pins = dict(
        book_id=key,
        book_version=m["version"],
        book_digest=build_digest,
        ruleset_id=m["ruleset"]["id"],
        ruleset_version=m["ruleset"]["version"],
        ruleset_digest=system.digest,
        contract_version=1,
        manual_digest=sha(manual),
    )
    if hooks is not None:
        check(
            all(
                callable(getattr(hooks, k, None))
                for k in ("bind", "seed", "validate", "reduce", "permits")
            )
        )
    return BookPack(
        root,
        freeze(pins),
        freeze(m),
        freeze(cast),
        freeze(world),
        freeze(assets),
        freeze(caps),
        system.system,
        attribution,
        manual,
        components,
        hooks,
    )


class Catalog:
    def __init__(self, dirs, systems, base=None, hooks=None):
        self.releases = {}
        self.latest = {}
        for folder in dirs:
            for path in sorted(folder.glob("*/book.json")):
                pack = load(
                    path.parent,
                    systems,
                    base or (ROOT / "keeper/AGENTS.md").read_bytes(),
                    (hooks or {}).get(path.parent.name),
                )
                key, version = pack.pins["book_id"], pack.pins["book_version"]
                check((key, version) not in self.releases, 422, "duplicate_build")
                self.releases[key, version] = pack
                if key not in self.latest or self.version(
                    self.latest[key]
                ) < self.version(pack):
                    self.latest[key] = pack

        self.releases = freeze(self.releases)
        self.latest = freeze(self.latest)

    @staticmethod
    def version(pack):
        return tuple(map(int, pack.pins["book_version"].split(".")))

    def resolve(self, i):
        pack = self.releases.get((i["book_id"], i["book_version"]))
        if not pack or any(i[k] != v for k, v in pack.pins.items()):
            raise Error(409, "build_unavailable")
        return pack

    def build(self, key):
        if key not in self.latest:
            raise Error()
        return self.latest[key]


def synopsis(pack):
    m = pack.manifest
    public = {
        k: m["public"][k]
        for k in (
            "tone",
            "setting",
            "players",
            "minutes",
            "synopsis",
            "hooks",
            "rulesSummary",
        )
        if k in m["public"]
    }
    for k in ("cover", "emblem"):
        if k in m["public"]:
            public[k] = "/api/v1/public/" + pack.assets[m["public"][k]]["sha256"]
    credits = {
        k: m["credits"][k]
        for k in ("byline", "sourceLabel", "source", "licenseLabel", "license")
        if k in m["credits"]
    }
    return dict(
        id=m["id"],
        title=m["title"],
        public=public,
        theme=dict(m.get("theme", {})),
        chargenPolicy=m["chargen"]["policy"],
        byline=m["credits"]["byline"],
        license=m["credits"]["licenseLabel"],
        credits=credits,
        attribution=pack.attribution,
    )
