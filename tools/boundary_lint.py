"""Audit import direction, shared vocabulary and static web imports."""

import ast
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEAK = re.compile(
    r"beacon|lockwood|legacy_sheet|雾港|/api/mirror|\b(?:hp|san|mp|luck|d100)\b", re.I
)
WEB_IMPORT = re.compile(
    r'(?:from\s*|import\s*\(?\s*|@import\s*)["\'][^"\']*(?:books(?:\.local)?|rulesets)/'
)
LAYERS = {"platform", "engine", "rulesets", "books", "books.local", "web", "keeper"}


def imports(path, source, package):
    tree = ast.parse(source, filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                yield n.name
        if isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level:
                try:
                    mod = importlib.util.resolve_name("." * node.level + mod, package)
                except ImportError:
                    yield "books.invalid"
            for n in node.names:
                yield mod + "." + n.name
        if (
            isinstance(node, ast.Call)
            and node.args
            and getattr(node.func, "id", getattr(node.func, "attr", ""))
            in ("__import__", "import_module")
        ):
            if isinstance(node.args[0], ast.Constant):
                yield str(node.args[0].value)


def audit(root=ROOT):
    for base in (
        root / "src/storybooks",
        root / "books",
        root / "books.local",
        root / "web",
        root / "keeper",
    ):
        for path in sorted(base.rglob("*")):
            if path.suffix not in (
                ".js",
                ".mjs",
                ".css",
                ".html",
                ".py",
                ".json",
                ".md",
                ".sql",
                ".svg",
                ".ts",
            ):
                continue
            source = path.read_text()
            parts = path.relative_to(root).parts
            layer = parts[2] if parts[0] == "src" else parts[0]
            if layer not in LAYERS:
                continue
            if layer in ("platform", "engine", "web", "keeper") and LEAK.search(source):
                yield f"{path}: shared content leak"
            if layer == "web" and (
                WEB_IMPORT.search(source)
                or re.search(
                    r"(?:src|href|url)\s*[=(]\s*[\x22\x27]?[^\s\x22\x27]*books(?:\.local)?/",
                    source,
                )
            ):
                yield f"{path}: static dependency"
            if path.suffix != ".py":
                continue
            package = ".".join(parts[1:-1] if parts[0] == "src" else parts[:-1])
            for name in imports(path, source, package):
                segments = name.removeprefix("storybooks.").split(".")
                target = segments[0]
                bad = (
                    target in {"books", "web"}
                    or (layer == "platform" and target in ("engine", "rulesets"))
                    or (layer == "engine" and target == "rulesets")
                )
                if layer in ("books", "books.local") and target == "books":
                    bad = segments[1:2] != list(parts[1:2])
                if (
                    layer == "rulesets"
                    and target == "rulesets"
                    and len(parts) > 4
                    and segments[1:2] not in ([parts[3]], ["percentile"])
                ):
                    bad = True
                if bad:
                    yield f"{path}: forbidden import {name}"


if __name__ == "__main__":
    errors = list(audit())
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        sys.exit(1)
    print("Boundary checks passed")
