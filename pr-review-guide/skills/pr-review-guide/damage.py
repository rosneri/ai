#!/usr/bin/env python3
"""Find guides that version 0.1.0 of this tool damaged, and repair them on request.

A refresh with 0.1.0 read backslashes in a guide as commands, so \\n in the code
became a line break and \\\\ became \\. This check compares the code in each guide
with the pull request at the commit the guide covers, and with saved versions.

Usage:
  python3 damage.py [PATH ...]            check, change nothing
  python3 damage.py --repair PATH ...     put the damaged code back

PATH is a guide or a folder. With no PATH, the usual folders are checked. The code
comes from a local clone when the guide links to one, or from GitHub through gh.
Each guide gets one answer:

  fine         every line of code is in the pull request at that commit
  damaged      code was changed by a refresh. --repair puts it back
  rebuild      it may describe someone else's work, from a rerun after a merge
  cannot tell  followed by the reason
"""
from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, unquote

from guides import default_roots, read_whole, review_in, write_whole
from identity import Identity, identity_of, plain
from refresh import collect, upgrade_main
from versions import announce, first_copy, keep, saved

ESCAPES = {"a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\"}
SNIPPET = re.compile(r'(<pre class="snip">\s*<code\b[^>]*>)(.*?)(</code>)', re.S)
FILE_LINK = re.compile(r'<a class="file" href="([^"]+)"[^>]*>(.*?)</a>', re.S)
CUT = re.compile(r"^(?://|#|/\*|<!--|\*)?\s*(?:\.\.\.|…).*$")


def damaged(text: str) -> str:
    """What one refresh with 0.1.0 made of the text."""

    def one(match: re.Match[str]) -> str:
        code = match.group(1)
        if code[0] in "0123":
            return chr(int(code, 8) & 0xFF)
        return ESCAPES.get(code, match.group(0))

    return re.sub(r"\\(0[0-7]{0,2}|[1-3][0-7]{2}|.)", one, text, flags=re.S)


class Unreachable(Exception):
    pass


def run(*command: str) -> str:
    try:
        done = subprocess.run(command, capture_output=True, timeout=60)
    except FileNotFoundError:
        raise Unreachable(f"{command[0]} is not installed") from None
    except subprocess.TimeoutExpired:
        raise Unreachable(f"{command[0]} did not answer") from None
    if done.returncode:
        lines = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise Unreachable(lines[-1] if lines else f"{command[0]} failed")
    return done.stdout.decode("utf-8", "replace")


class Clone:
    """The pull request's code, from a clone on this computer."""

    def __init__(self, folder: str, who: Identity) -> None:
        self.git = ("git", "-C", folder)
        self.head = run(*self.git, "rev-parse", "--verify", "--quiet", f"{who.head}^{{commit}}").strip()
        self.start = ""

    def own_files(self, base: str) -> set[str]:
        start = run(*self.git, "merge-base", base, self.head).strip()
        if start == self.head:
            raise Unreachable("the pull request is part of its target branch here")
        self.start = start
        return set(filter(None, run(*self.git, "diff", "--name-only", "--no-renames", "-z", start, self.head).split("\0")))

    def read(self, ref: str, name: str) -> str:
        return run(*self.git, "show", f"{ref}:{name}")


class GitHub:
    """The pull request's code, from GitHub."""

    def __init__(self, who: Identity) -> None:
        self.repo = who.repo
        self.head = self.api(f"commits/{who.head}", ".sha").strip()
        self.start = ""

    def api(self, path: str, pick: str) -> str:
        return run("gh", "api", f"repos/{self.repo}/{path}", "--jq", pick)

    def own_files(self, base: str) -> set[str]:
        both = json.loads(self.api(f"compare/{quote(base, safe='')}...{self.head}", "{start: .merge_base_commit.sha, files: [.files[] | .filename, .previous_filename]}"))
        if both["start"] == self.head:
            raise Unreachable("the pull request is part of its target branch")
        self.start = both["start"]
        if len(both["files"]) >= 600:
            raise Unreachable("GitHub lists only the first 300 files")
        return set(filter(None, both["files"]))

    def read(self, ref: str, name: str) -> str:
        return run("gh", "api", "-H", "Accept: application/vnd.github.raw", f"repos/{self.repo}/contents/{quote(name)}?ref={ref}")


def clones(page: str, who: Identity) -> list[str]:
    """Folders of clones the guide links into, when they belong to the same repository."""
    found: dict[str, None] = {}
    for link in FILE_LINK.findall(page):
        path = re.sub(r"(?::\d+)+$", "", unquote(html.unescape(link[0]).partition("://file")[2]))
        folder = next((p for p in Path(path).parents if p.is_dir()), None) if path.startswith("/") else None
        if folder is None or folder == Path("/"):
            continue
        try:
            origin = run("git", "-C", str(folder), "remote", "get-url", "origin").strip()
        except Unreachable:
            continue
        if re.search(rf"[/:]{re.escape(who.repo)}(?:\.git)?/?$", origin, re.I):
            found[run("git", "-C", str(folder), "rev-parse", "--show-toplevel").strip()] = None
            break
    return list(found)


def source_of(page: str, who: Identity) -> Clone | GitHub:
    for folder in clones(page, who):
        try:
            return Clone(folder, who)
        except Unreachable:
            continue
    return GitHub(who)


def base_of(source: Clone | GitHub, who: Identity) -> str:
    """The target branch as the pull request last saw it. After a merge, the branch itself moved on."""
    if who.pull:
        try:
            return run("gh", "api", f"repos/{who.repo}/pulls/{who.pull}", "--jq", ".base.sha").strip()
        except Unreachable:
            if isinstance(source, GitHub):
                raise
    name = who.base or "main"
    return f"origin/{name}" if isinstance(source, Clone) else name


@dataclass
class Report:
    path: Path
    state: str
    notes: list[str] = field(default_factory=list)
    repaired: str = ""


HIDDEN = "\ue000"


def hide_comments(main: str) -> str:
    """The template's comments hold examples of snippets. Every place in the page stays the same."""
    return re.sub(r"<!--.*?-->", lambda match: match.group(0).replace("<", HIDDEN), main, flags=re.S)


def snippet_files(main: str) -> dict[int, str]:
    """The file each snippet shows, by the place of the snippet in the page."""
    files = {}
    for match in SNIPPET.finditer(main):
        named = re.search(r'data-file="([^"]+)"', match.group(1))
        if named:
            files[match.start()] = html.unescape(named.group(1))
            continue
        link = FILE_LINK.search(main, match.end(), match.end() + 2000)
        files[match.start()] = re.sub(r":\d+(?:-\d+)?$", "", plain(link.group(2))) if link else ""
    return files


def body_of(line: str, diff: bool) -> str:
    return (line[1:] if diff and line[:1] in ("+", "-", " ") else line).strip()


def repair_code(text: str, source: list[str]) -> str:
    """The code with every damaged source line put back."""
    known = set(source)
    for line in source:
        if "\\" not in line:
            continue
        broken = line
        for _ in range(3):  # One refresh, or a few.
            before, broken = broken, damaged(broken)
            if broken == before:
                break
            if broken in known or not broken.strip():
                continue
            place = re.compile(r"(?m)^([+\- ]?[ \t]*)" + re.escape(broken) + r"[ \t]*$")
            text = place.sub(lambda match: match.group(1) + line, text)
    return text


def unknown_lines(text: str, source: list[str], diff: bool) -> list[str]:
    known = set(source)
    out = []
    for line in text.splitlines():
        body = body_of(line, diff)
        if not body or body in known or "[hidden: " in line or line.startswith(("@@", "\\ No newline")) or CUT.match(body):
            continue
        whole = [other for other in source if len(body) > 3 and body in other]
        # A shortened line is fine, unless the part that is missing could be damage.
        if not whole or all(damaged(other) != other for other in whole):
            out.append(line)
    return out


def from_saved(path: Path, main: str) -> str:
    """The review before the damage, when a saved version proves it."""
    for version in reversed(saved(path)):
        try:
            before = review_in(read_whole(version))
        except (OSError, UnicodeError):
            continue
        if not before:
            continue
        # Version 0.6.0 also changed where code links go.
        for about in (Identity(), identity_of(before)):
            good = upgrade_main(before, about)
            if good != main and damaged(good) == main:
                return from_saved(path, good) or good  # The saved version can be damaged too.
    return ""


def check(path: Path) -> Report:
    try:
        page = read_whole(path)
        main = review_in(page)
    except (OSError, UnicodeError) as err:
        return Report(path, "cannot tell", [str(err)])
    if not main or not re.search(r"<details\b", main):
        return Report(path, "", ["not a review guide"])
    good = from_saved(path, main)
    notes = ["a saved version shows the code before the damage"] if good else []
    current = hide_comments(good or main)

    who = identity_of(page)
    try:
        if not who.repo or not who.head:
            raise Unreachable("the guide does not say which repository or commit it is about")
        source = source_of(page, who)
    except Unreachable as err:
        if good:
            return Report(path, "damaged", notes, page.replace(main, good, 1))
        return Report(path, "cannot tell", [f"no code to compare with: {err}"])

    files = snippet_files(current)
    own: set[str] = set()
    try:
        own = source.own_files(base_of(source, who))
    except Unreachable as err:
        notes.append(f"not checked for other people's work: {err}")

    def lines(name: str) -> list[str]:
        found: list[str] = []
        for ref in filter(None, (source.head, source.start)):
            try:
                found += [line.strip() for line in source.read(ref, name).splitlines()]
            except Unreachable:
                pass  # New or deleted files exist on one side only.
        return found

    names = sorted(set(filter(None, files.values())))
    with ThreadPoolExecutor(8) as pool:
        texts = dict(zip(names, pool.map(lines, names)))
    everything = [line for name in names for line in texts[name]]

    broken, unknown = 0, 0

    def snippet(match: re.Match[str]) -> str:
        nonlocal broken, unknown
        text = html.unescape(match.group(2))
        code = texts.get(files.get(match.start(), "")) or everything
        fixed = repair_code(text, code) if "<" not in match.group(2) else text
        diff = 'data-lang="diff"' in match.group(1)
        unknown += len(unknown_lines(fixed, code, diff))
        if fixed == text:
            return match.group(0)
        broken += 1
        return match.group(1) + html.escape(fixed, quote=False) + match.group(3)

    fixed_main = SNIPPET.sub(snippet, current).replace(HIDDEN, "<")
    if broken:
        notes.append(f"{broken} code block{'s differ' if broken > 1 else ' differs'} from the pull request")
        if not good:
            notes.append("its text and diagrams have no saved version to compare with")
    foreign = sorted({name for place, name in files.items() if name and own and name not in own and shows_change(current, place)})
    if unknown:
        notes.append(f"{unknown} line{'s' if unknown > 1 else ''} of code not found in the pull request at {who.head[:7]}")
    if foreign:
        notes.append("shows changes to files that this pull request does not change: " + ", ".join(foreign))
    if broken or good:
        return Report(path, "damaged", notes, page.replace(main, fixed_main, 1))
    if foreign:
        return Report(path, "rebuild", notes)
    if unknown or not (files or good):
        return Report(path, "cannot tell", notes or ["the guide shows no code"])
    return Report(path, "fine", notes)


def shows_change(main: str, place: int) -> bool:
    match = SNIPPET.match(main, place)
    return bool(match) and re.search(r"(?m)^[+-]", html.unescape(match.group(2))) is not None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--repair", action="store_true")
    args = ap.parse_args()
    if args.repair and not args.paths:
        ap.error("--repair needs the guides to repair")
    missing = [path for path in args.paths if not path.exists()]
    if missing:
        ap.error(f"no such file or folder: {missing[0]}")

    counts: dict[str, int] = {}
    for path in collect(args.paths or default_roots()):
        report = check(path)
        if not report.state:
            continue
        if args.repair and report.state == "damaged":
            announce(first_copy([path]))
            before = keep(path)
            write_whole(path, report.repaired, same_age=True)
            report.state = "repaired"
            report.notes.append(f"the damaged version is {before}")
        counts[report.state] = counts.get(report.state, 0) + 1
        print(f"{report.state:<12} {path}")
        for text in report.notes:
            print(f"             {text}")
        sys.stdout.flush()
    print(", ".join(f"{count} {state}" for state, count in counts.items()) or "No guides found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
