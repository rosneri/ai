"""Read code from git: files, the pull request's own changes, and the lines a guide shows."""
from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache

from protect import hide_secrets


class NoCode(Exception):
    """The commit, the file or the lines are not there. The message says which."""


def git(repo: str, *args: str) -> str:
    done = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if done.returncode:
        lines = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise NoCode(lines[-1] if lines else "git failed")
    return done.stdout.decode("utf-8", "surrogateescape")


def clean(text: str) -> str:
    """Text that can be written to a page. Bytes that are not UTF-8 become a mark."""
    return text.encode("utf-8", "surrogateescape").decode("utf-8", "replace")


def lines_in(text: str) -> tuple[str, ...]:
    """The lines of a file as a guide may show and remember them: likely secrets are hidden."""
    lines = hide_secrets(clean(text))[0].split("\n")
    if lines and not lines[-1]:
        lines.pop()
    return tuple(line.rstrip("\r") for line in lines)


@dataclass(frozen=True)
class Place:
    """A file, or lines in it. With old, in the version before the pull request."""

    path: str
    first: int = 0
    last: int = 0
    old: bool = False

    @staticmethod
    def read(text: str, old: bool = False) -> Place:
        """From "path", "path:12" or "path:12-20". With "old:" in front, before the pull request."""
        text = text.strip()
        if text.startswith("old:"):
            text, old = text[4:], True
        match = re.fullmatch(r"(.+?)(?::(\d+)(?:-(\d+))?)?", text, re.S)
        if not match:
            raise NoCode("a place needs a path")
        first = int(match.group(2) or 0)
        last = int(match.group(3) or first)
        if last < first:
            first, last = last, first
        return Place(match.group(1), first, last, old)

    def __str__(self) -> str:
        lines = f":{self.first}" if self.first else ""
        return self.path + lines + (f"-{self.last}" if self.last > self.first else "")

    def at(self, first: int) -> Place:
        return Place(self.path, first, first + self.last - self.first, self.old)


@lru_cache(maxsize=512)
def file_lines(repo: str, commit: str, path: str) -> tuple[str, ...]:
    """The lines of a file at a commit."""
    try:
        text = git(repo, "cat-file", "blob", f"{commit}:{path}")
    except NoCode:
        raise NoCode(f"{path} is not in the code at {commit[:12]}") from None
    if "\0" in text[:8000]:
        raise NoCode(f"{path} is not a text file")
    return lines_in(text)


@dataclass(frozen=True)
class Row:
    """One line of a change: its sign, its numbers before and after, and its text."""

    sign: str
    before: int
    after: int
    text: str


# Settings of the user and of the pull request that would change how a diff is written.
PLAIN = ("-c", "diff.suppressBlankEmpty=false", "-c", "diff.submodule=short", "-c", "diff.algorithm=default")
HUNK = re.compile(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


@lru_cache(maxsize=512)
def rows_of(repo: str, base: str, head: str, path: str, was: str = "") -> tuple[Row, ...]:
    """The whole file with the pull request's changes in it. Empty when it does not change."""
    names = [f":(literal){name}" for name in dict.fromkeys([was or path, path])]
    patch = git(
        repo, *PLAIN, "diff", "-M", "-a", "--no-color", "--no-ext-diff", "--no-textconv", "-U1000000", base, head, "--", *names
    )  # fmt: skip
    rows: list[Row] = []
    before = after = 0
    inside = False
    for line in patch.split("\n"):
        hunk = HUNK.match(line)
        if hunk and not inside:
            before, after = int(hunk.group(1)), int(hunk.group(2))
            inside = True
        elif line.startswith("diff --git "):
            inside = False
        elif inside and line[:1] in ("+", "-", " "):
            sign, text = line[0], line[1:].rstrip("\r")
            rows.append(Row(sign, before if sign != "+" else 0, after if sign != "-" else 0, text))
            before += sign != "+"
            after += sign != "-"
    texts = hide_secrets(clean("\n".join(row.text for row in rows)))[0].split("\n")
    return tuple(Row(row.sign, row.before, row.after, text) for row, text in zip(rows, texts))


def excerpt(repo: str, base: str, head: str, place: Place, was: str = "") -> tuple[bool, str]:
    """The lines of a place, exactly as they are in the code. True when they come as a diff."""
    lines = file_lines(repo, base if place.old else head, (was or place.path) if place.old else place.path)
    if not place.first or place.last > len(lines):
        raise NoCode(f"{place} has {len(lines)} lines" if place.first else f"{place} needs lines, such as :12-20")
    rows = rows_of(repo, base, head, place.path, was)
    number = "before" if place.old else "after"
    inside = [index for index, row in enumerate(rows) if place.first <= getattr(row, number) <= place.last]
    part = rows[inside[0] : inside[-1] + 1] if inside else ()
    if not place.old and inside:
        # Lines that were removed right before the first line belong to the change of that line.
        start = inside[0]
        while part[0].sign == "+" and start and rows[start - 1].sign == "-":
            start -= 1
        part = rows[start : inside[-1] + 1]
    if not any(row.sign != " " for row in part):
        return False, "\n".join(lines[place.first - 1 : place.last])
    olds, news = [r.before for r in part if r.before], [r.after for r in part if r.after]
    # A side without lines names the line before it, as git does.
    index = rows.index(part[0])
    old_start = olds[0] if olds else next((r.before for r in reversed(rows[:index]) if r.before), 0)
    new_start = news[0] if news else next((r.after for r in reversed(rows[:index]) if r.after), 0)
    header = f"@@ -{old_start},{len(olds)} +{new_start},{len(news)} @@"
    return True, "\n".join([header, *(row.sign + row.text for row in part)])


def whole_change(repo: str, base: str, head: str, path: str, was: str = "", most: int = 400) -> tuple[str, int]:
    """The change to a file as a diff with three lines around each change, and how many lines were left out."""
    rows = rows_of(repo, base, head, path, was)
    near = {at + step for at, row in enumerate(rows) if row.sign != " " for step in range(-3, 4)}
    out: list[str] = []
    part: list[Row] = []
    left = 0
    old = new = 0  # The last line before the part.
    for at in range(len(rows) + 1):
        if at in near and at < len(rows):
            part.append(rows[at])
            continue
        if part:
            olds, news = [r.before for r in part if r.before], [r.after for r in part if r.after]
            room = max(0, most - len(out))
            if room:
                shown = part[:room]
                header = f"@@ -{olds[0] if olds else old},{sum(r.sign != '+' for r in shown)} +{news[0] if news else new},{sum(r.sign != '-' for r in shown)} @@"
                out += [header, *(row.sign + row.text for row in shown)]
            left += max(0, len(part) - room)
            old, new = (olds or [old])[-1], (news or [new])[-1]
            part = []
        if at < len(rows):
            old, new = rows[at].before or old, rows[at].after or new
    return "\n".join(out), left


def mark(lines: tuple[str, ...], number: int) -> str:
    """A short text for a line and its neighbours, to find the line again in a later version."""
    near = [lines[at - 1].strip() if 0 < at <= len(lines) else "" for at in (number - 1, number, number + 1)]
    return hashlib.sha256("\n".join(near).encode("utf-8", "replace")).hexdigest()[:10]


def find_again(lines: tuple[str, ...], marked: str, near: int) -> int:
    """The line with this mark, the closest one to where it was. 0 when it is gone."""
    hits = [at for at in range(1, len(lines) + 1) if mark(lines, at) == marked]
    return min(hits, key=lambda at: abs(at - near), default=0)


def find_lines(lines: tuple[str, ...], wanted: list[str], near: int) -> int:
    """Where these lines stand one after the other, the closest to where they were. 0 when they changed."""
    size = len(wanted)
    hits = [at + 1 for at in range(len(lines) - size + 1) if list(lines[at : at + size]) == wanted]
    return min(hits, key=lambda at: abs(at - near), default=0) if size else 0
