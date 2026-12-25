#!/usr/bin/env python3
"""Find the guide for a pull request, and a file name that no other guide uses.

Usage:
  python3 find.py --repo OWNER/NAME (--pr NUMBER | --branch NAME) [--folder FOLDER]

FOLDER is where a new guide goes, ~/pr-review-guides by default. The usual
folders (README.md) are searched too. Each line of the output starts with a word:

  guide  PATH    the guide for this work. Update this one
  older  PATH    an earlier guide for the same work. Leave it
  ask    PATH    could be the guide, but it does not say for which repository or
                 pull request. Ask the user before touching it
  write  PATH    where a new guide goes. Nothing is there yet
"""
from __future__ import annotations

import argparse
import re
from pathlib import Path

from guides import default_roots, html_files, left_behind, looks_like_guide, new_guides_folder
from identity import NAME, Identity, identity_of


def slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._]+", "-", text).strip("-.") or "branch"


def free_path(folder: Path, wanted: Identity) -> Path:
    owner, name = wanted.repo.split("/")
    end = str(wanted.pull or slug(wanted.branch))
    names = [f"guide-{slug(name)}-{end}", f"guide-{owner}-{slug(name)}-{end}"]
    names += [f"{names[1]}-{number}" for number in range(2, 1000)]
    return next(path for stem in names if not (path := folder / f"{stem}.html").exists())


def could_be(path: Path, found: Identity, wanted: Identity) -> bool:
    """An unclear guide that a person would take for this one, by its name or its header."""
    if found.key or (found.repo and found.repo.lower() != wanted.repo.lower()):
        return False
    if path.name == "guide.html" or found.repo:
        return True
    end = str(wanted.pull or slug(wanted.branch))
    return re.search(rf"(?:^|-){re.escape(end)}(?:-|$)", path.stem) is not None


def find(wanted: Identity, folder: Path) -> tuple[list[Path], list[Path], Path]:
    """The guides for this work, newest first. Those that could be one. Where a new one goes."""
    pages = dict.fromkeys(
        page.resolve() for root in [folder, *default_roots()] if root.is_dir() for page in html_files(root)
    )
    same, unclear = [], []
    for page in pages:
        text = page.read_text(encoding="utf-8", errors="replace")
        if not looks_like_guide(text):
            continue
        found = identity_of(text)
        if found.key == wanted.key:
            same.append(page)
        elif could_be(page, found, wanted):
            unclear.append(page)
    same.sort(key=lambda page: page.stat().st_mtime, reverse=True)
    return same, ([] if same else unclear), free_path(folder, wanted)


def elsewhere(wanted: Identity) -> list[Path]:
    """Guides for this work in the usual folders, when the user's own list of folders leaves those out."""
    pages = [page for root in left_behind() for page in html_files(root)]
    return [page for page in pages if identity_of(page.read_text(encoding="utf-8", errors="replace")).key == wanted.key]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", required=True, help="owner/name on GitHub")
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--pr", type=int)
    which.add_argument("--branch")
    ap.add_argument("--folder", type=Path, default=new_guides_folder())
    args = ap.parse_args()
    if not re.fullmatch(NAME, args.repo):
        ap.error("--repo needs the form owner/name")
    wanted = Identity(args.repo, args.pr or 0, args.branch or "")
    same, unclear, new = find(wanted, args.folder.expanduser().resolve())
    for index, page in enumerate(same):
        print(f"{'older' if index else 'guide'}  {page}")
    for page in unclear:
        print(f"ask    {page}")
    print(f"write  {new}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
