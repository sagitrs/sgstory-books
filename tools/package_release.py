"""Build a clean, reproducible story-books release tarball.

Public release bundles only repo-tracked `books/`. Pass `--include-local-books`
exclusively for private operator deployments that host private local book packs.
"""

import argparse
import hashlib
import os
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCLUDE_PATHS = (
    "pyproject.toml",
    "README.md",
    "docs",
    "src",
    "web",
    "keeper",
    "tools",
    "books",
    "deploy",
)
EXCLUDE_PARTS = {"__pycache__", ".git", ".phase-work", "node_modules", "runtime"}


def should_include(path: Path) -> bool:
    if any(part in EXCLUDE_PARTS for part in path.parts):
        return False
    if path.suffix in (".pyc", ".pyo", ".sqlite", ".sqlite-wal", ".sqlite-shm"):
        return False
    return path.is_file() and not path.is_symlink()


def package(output: Path, include_local_books: bool = False) -> tuple[int, str]:
    roots = list(INCLUDE_PATHS)
    if include_local_books and (ROOT / "books.local").is_dir():
        roots.append("books.local")

    files = []
    for entry in roots:
        target = ROOT / entry
        if target.is_file():
            files.append(target)
        elif target.is_dir():
            for child in sorted(target.rglob("*")):
                if should_include(child):
                    files.append(child)

    output.parent.mkdir(parents=True, exist_ok=True)
    added_dirs: set[str] = set()
    with tarfile.open(output, "w:gz", format=tarfile.PAX_FORMAT) as tf:
        for file in files:
            rel = file.relative_to(ROOT)
            for parent in reversed(rel.parents):
                if parent == Path("."):
                    continue
                dname = parent.as_posix()
                if dname not in added_dirs:
                    added_dirs.add(dname)
                    dinfo = tarfile.TarInfo(name=dname)
                    dinfo.type = tarfile.DIRTYPE
                    dinfo.mode = 0o755
                    dinfo.uid = 0
                    dinfo.gid = 0
                    dinfo.uname = "root"
                    dinfo.gname = "root"
                    dinfo.mtime = 0
                    tf.addfile(dinfo)
            arcname = rel.as_posix()
            info = tf.gettarinfo(file, arcname=arcname)
            info.mode = 0o755 if (info.mode & 0o111) else 0o644
            info.uid = 0
            info.gid = 0
            info.uname = "root"
            info.gname = "root"
            info.mtime = 0
            with file.open("rb") as src:
                tf.addfile(info, src)

    h = hashlib.sha256()
    with output.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return len(files), h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description="Package story-books release tarball")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=ROOT / "dist" / "story-books-release.tar.gz",
    )
    parser.add_argument(
        "--include-local-books",
        action="store_true",
        help="Include private gitignored books.local/ packs (private deployment only)",
    )
    args = parser.parse_args()
    count, digest = package(args.output, args.include_local_books)
    size_mb = os.path.getsize(args.output) / (1024 * 1024)
    print(
        f"Packaged {count} files -> {args.output} ({size_mb:.2f} MiB, sha256={digest})"
    )


if __name__ == "__main__":
    main()
