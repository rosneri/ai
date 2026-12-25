#!/usr/bin/env python3
"""Keep the versions of a guide, and go back to one of them.

Usage:
  python3 versions.py keep PATH      save the guide as it is now, before it changes
  python3 versions.py list PATH      show the saved versions, oldest first
  python3 versions.py restore PATH VERSION
                                     go back to a saved version

Saved versions stay next to the guide: guide.html.bak, guide.html.2.bak, and so
on. No saved version is ever replaced. Going back saves the current guide first.

The first time a tool is about to change a guide, it also copies every guide in
that folder and in the usual folders, saved versions included, to one place.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import time
from pathlib import Path

from guides import default_roots, html_files, looks_like_guide, state_dir, write_whole


def saved(path: Path) -> list[Path]:
    """The saved versions of a guide, oldest first."""
    pattern = re.compile(re.escape(path.name) + r"(?:\.(\d+))?\.bak")
    found = []
    for other in path.parent.iterdir():
        match = pattern.fullmatch(other.name)
        if match and other.is_file():
            found.append((int(match.group(1) or 1), other))
    return [other for _number, other in sorted(found)]


def number_of(path: Path, version: Path) -> int:
    middle = version.name[len(path.name) : -len(".bak")]
    return int(middle.lstrip(".") or 1)


def keep(path: Path) -> Path:
    """Save the guide as it is now. Returns the saved version."""
    path = path.resolve()
    versions = saved(path)
    content = path.read_bytes()
    if versions and versions[-1].read_bytes() == content:
        return versions[-1]
    number = number_of(path, versions[-1]) + 1 if versions else 1
    while True:
        target = path.with_name(path.name + (".bak" if number == 1 else f".{number}.bak"))
        try:
            with target.open("xb") as f:
                f.write(content)
        except FileExistsError:
            number += 1
            continue
        shutil.copystat(path, target)
        return target


def is_guide(path: Path) -> bool:
    try:
        return looks_like_guide(path.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return False


def first_copy(paths: list[Path]) -> Path | None:
    """Copy each guide folder once, before anything in it changes. Returns the place if it copied."""
    place = state_dir() / "first-copy"
    folders = {root.resolve() for root in default_roots()} | {path.resolve().parent for path in paths}
    copied = False
    for folder in sorted(folders):
        target = place / folder.relative_to(folder.anchor)
        if (target / ".complete").exists():
            continue
        files = []
        for guide in html_files(folder):
            if is_guide(guide):
                files += [guide, *saved(guide)]
        if not files:
            continue
        target.mkdir(parents=True, exist_ok=True, mode=0o700)
        for file in files:
            shutil.copy2(file, target / file.name)
        (target / ".complete").touch()
        copied = True
    return place if copied else None


def announce(place: Path | None) -> None:
    if place:
        print(f"One full copy of your guides, made before the first change: {place}", file=sys.stderr)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["keep", "list", "restore"])
    ap.add_argument("path", type=Path)
    ap.add_argument("version", nargs="?", type=int)
    args = ap.parse_args()
    path = args.path.expanduser()
    if not path.is_file():
        ap.error(f"no such guide: {path}")
    if path.suffix == ".bak":
        ap.error("name the guide itself, not a saved version")
    path = path.resolve()
    if args.action == "keep":
        announce(first_copy([path]))
        print(keep(path))
        return 0
    versions = {number_of(path, version): version for version in saved(path)}
    if args.action == "list":
        for number, version in versions.items():
            when = time.strftime("%Y-%m-%d %H:%M", time.localtime(version.stat().st_mtime))
            print(f"{number}  {when}  {version.stat().st_size:>8} bytes  {version}")
        if not versions:
            print("No saved versions yet.")
        return 0
    if args.version not in versions:
        known = ", ".join(map(str, versions)) or "none"
        ap.error(f"restore needs the number of a saved version. Saved: {known}")
    content = versions[args.version].read_bytes().decode("utf-8")
    now = keep(path)
    write_whole(path, content)
    print(f"{path} is back at version {args.version}. The guide before that is {now}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as err:
        raise SystemExit(f"Nothing changed. {err.strerror}: {err.filename}") from None
