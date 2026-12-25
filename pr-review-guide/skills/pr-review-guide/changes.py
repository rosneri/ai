#!/usr/bin/env python3
"""Say what changed in a pull request since its guide was written.

Brings the old commit up to date with the target branch, then compares it with
the new one. Work that came in from the target branch (a merge or a rebase) is
not the pull request's work, so it is left out. Conflict fixes count.
Nothing in the working tree or the branches changes.

Usage:
  python3 changes.py --base BASE --old SHA --new SHA [--repo PATH]

BASE is the target branch, or a commit on it. The first line of the output is the answer:

  same          the pull request is as the guide describes it
  changed       followed by the files, each with the command that shows its changes:
                  new       the pull request did not touch this file before
                  changed   its change to this file is different now
                  gone      the pull request no longer touches this file
                  resolved  a conflict with the target branch was fixed; the pull
                            request's own lines are the same, their place may not be
  cannot tell   followed by the reason. Do not update the guide. Exit code 3.
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys


class CannotTell(Exception):
    pass


def git(repo: str, *args: str) -> str:
    # Decoded here: as text, Python would make a new line of every lone carriage return.
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if done.returncode:
        said = done.stderr.decode("utf-8", "replace").strip()
        raise CannotTell(said.splitlines()[-1] if said else "git failed")
    return done.stdout.decode("utf-8", "surrogateescape")


def commit(repo: str, name: str, what: str) -> str:
    try:
        return git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{name}^{{commit}}").strip()
    except CannotTell:
        raise CannotTell(f"the {what} {name} is not in this copy of the repository") from None


def own_start(repo: str, base: str, head: str) -> str:
    """Where the pull request's own work begins: the newest target branch commit it holds."""
    try:
        start = git(repo, "merge-base", base, head).strip()
    except CannotTell:
        raise CannotTell(f"{head[:12]} shares no history with the target branch") from None
    if start == head:
        raise CannotTell(
            f"{head[:12]} is already part of the target branch. "
            "Pass the commit the target branch was at before the merge"
        )
    return start


def names(repo: str, before: str, after: str) -> set[str]:
    out = git(repo, "diff", "--no-renames", "--no-ext-diff", "--name-only", "-z", before, after)
    return set(filter(None, out.split("\0")))


def carried(repo: str, onto: str, old: str) -> tuple[str, set[str]]:
    """The old pull request brought up to date with the target branch: a tree, and its conflicts."""
    done = subprocess.run(
        ["git", "-C", repo, "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z", onto, old],
        capture_output=True,
        text=True,
        errors="surrogateescape",
    )
    tree, *conflicts = done.stdout.split("\0")
    if done.returncode not in (0, 1) or not re.fullmatch(r"[0-9a-f]{40,64}", tree):
        raise CannotTell("git could not bring the old commit up to date. This needs git 2.38 or newer")
    return tree, set(filter(None, conflicts))


def own_lines(repo: str, start: str, head: str, name: str, was: str = "", as_text: bool = False) -> list[str]:
    """The lines the pull request adds and removes in one file. With was, the file had that name before."""
    patch = git(
        repo, "-c", "diff.suppressBlankEmpty=false", "-c", "diff.submodule=short", "-c", "diff.algorithm=default",
        "diff", "-M" if was else "--no-renames", "--no-color", "--no-ext-diff", "--no-textconv",
        "--full-index", "-a" if as_text else "--binary", start, head, "--", *(f":(literal){one}" for one in filter(None, (was, name))),
    )  # fmt: skip
    head_part, mark, body = patch.partition("\n@@ ")
    if not mark:
        return patch.split("\n")
    # The first line of the body is the rest of the first @@ line, which starts with a minus too.
    return [line for line in body.split("\n")[1:] if line[:1] in ("+", "-")]


def compare(repo: str, base: str, old: str, new: str) -> list[tuple[str, str, str]]:
    """The files that differ: state, name, and the command that shows the difference."""
    base = commit(repo, base, "target branch")
    old = commit(repo, old, "commit the guide covers,")
    new = commit(repo, new, "new commit")
    if old == new:
        return []
    old_start, new_start = own_start(repo, base, old), own_start(repo, base, new)
    before, after = names(repo, old_start, old), names(repo, new_start, new)
    tree, conflicts = carried(repo, new_start, old)
    try:
        top = git(repo, "rev-parse", "--show-toplevel").strip("\n")
    except CannotTell:
        top = os.path.abspath(repo)  # A copy without files.
    diff = f"git -C {shlex.quote(top)} diff"
    rows = []
    for name in sorted(names(repo, tree, new)):
        source = tree
        if name not in before:
            state = "new"
        elif name not in after:
            state = "gone"
        elif name in conflicts:
            # The tree holds conflict markers and the target branch's lines here, so show the
            # pull request's whole change to this file instead.
            source = new_start
            same = own_lines(repo, old_start, old, name) == own_lines(repo, new_start, new, name)
            state = "resolved" if same else "changed"
        else:
            state = "changed"
        rows.append((state, name, f"{diff} {source} {new} -- {shlex.quote(name)}"))
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True, help="the pull request's target branch, or a commit on it")
    ap.add_argument("--old", required=True, help="the commit the guide covers")
    ap.add_argument("--new", default="HEAD", help="the pull request's newest commit")
    ap.add_argument("--repo", default=".", help="path of the local copy")
    args = ap.parse_args()
    try:
        rows = compare(args.repo, args.base, args.old, args.new)
    except CannotTell as reason:
        print(f"cannot tell\n{reason}")
        return 3
    print("changed" if rows else "same")
    for state, name, command in rows:
        print(f"{state:<8} {name}\n         {command}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
