"""The short form of a guide that Claude writes: a new one, or the one of the last run brought up to date."""
from __future__ import annotations

import html
import re

import tree
from content import Code, digest, places_of
from guides import SKILL
from source import NoCode, Place, file_lines, find_lines
from tree import Node

MANY = 40  # Above this number of files, the draft lists folders.
CLOSE = 10  # At most this many files are put under Read closely, the largest changes first.
FEW = 3  # A change of this many lines or fewer is not one of them, unless nothing is larger.


def about(facts: dict) -> dict:
    """What people wrote about the pull request, to see later whether they changed it."""
    return {
        "title": facts["title"],
        "description": digest(facts["description"]),
        "target": facts["target"],
        "state": facts["state"],
    }


def folder_of(path: str) -> str:
    return path.rpartition("/")[0]


def rows_for(facts: dict) -> dict[str, str]:
    """A first row for each file, by what kind of file it is. Claude moves them and writes the reasons."""
    tiers = {"source": "close", "tests": "skim", "other": "skim", "generated": "skip"}
    cells = {"close": 2, "skim": 1, "skip": 1}
    files = facts["files"]
    names: dict[str, list[str]] = {"close": [], "skim": [], "skip": []}
    size = {file["path"]: file["added"] + file["removed"] for file in files if file["kind"] == "source"}
    largest = sorted(size, key=lambda path: -size[path])[:CLOSE]
    closely = {path for path in largest if size[path] > FEW} or set(largest)
    for file in files:
        name = file["path"]
        still = not file["added"] and not file["removed"]  # Only moved, or a picture.
        if (still or len(files) > MANY and file["kind"] != "source") and folder_of(name):
            name = f"{folder_of(name)}/*"
        tier = "skip" if still else tiers[file["kind"]]
        if tier == "close" and file["path"] not in closely:
            tier = "skim"
        if name not in (one for these in names.values() for one in these):
            names[tier].append(name)
    return {
        tier: "\n".join(
            f'    <tr data-file="{html.escape(name)}">{"<td>…</td>" * cells[tier]}</tr>' for name in names[tier]
        )
        for tier in names
    }


def new(facts: dict) -> str:
    text = (SKILL / "content.html").read_text(encoding="utf-8")
    for tier, rows in rows_for(facts).items():
        text = text.replace(f"    {{{{{tier}}}}}", rows)
    return text


def moved(place: Place, facts: dict, old: Code) -> Place | None:
    """Where the same lines stand now. None when they are not there as they were."""
    commit = facts["start"] if place.old else facts["head"]
    files = {file["path"]: file for file in facts["files"]}
    path = files.get(place.path, {}).get("was", place.path) if place.old else place.path
    try:
        lines = file_lines(facts["folder"], commit, path)
    except NoCode:
        return None
    if not place.first:
        return place
    shown = old.kept.get("code " + old.key(place))
    if shown:
        diff, text = shown
        rows = text.split("\n")
        if diff:
            sign = "-" if place.old else "+"
            rows = [row[1:] for row in rows[1:] if row[:1] in (sign, " ")]
        first = find_lines(lines, rows, place.first)
    else:
        first = old.find(place, lines)
    return place.at(first) if first and first + place.last - place.first <= len(lines) else None


def update(record: dict, facts: dict) -> tuple[str, list[str]]:
    """The draft of the last run with its places on the new commit, and what Claude has to look at."""
    root, _problems = tree.read(record["draft"])
    old = Code({**facts, "files": record["files"]}, record["code"])
    before = {file["path"]: file["own"] for file in record["files"]}
    now = {file["path"]: file["own"] for file in facts["files"]}
    look: list[str] = []
    for node in root.walk():
        if node.get("data-at"):
            try:
                places = places_of(node)
            except NoCode:
                continue
            now_at = []
            for place in places:
                found = moved(place, facts, old)
                now_at.append(("old:" if place.old else "") + str(found or place))
                if not found:
                    node.attrs["data-lost"] = "the code changed here"
                    look.append(str(place))
            node.attrs["data-at"] = ", ".join(now_at)
            node.attrs.pop("data-side", None)
        name = node.get("data-file")
        if name in before and name in now and before[name] != now[name]:
            node.attrs["data-lost"] = "the change to this file is different now"
    tree.change(root, lambda node: [] if is_gone(node, before, now) else node)
    text = tree.write(root)
    return re.sub(r"\n\s*\n+", "\n", text), look


def is_gone(node: Node, before: dict, now: dict) -> bool:
    """A row for a file that the pull request does not touch any more."""
    name = node.get("data-file")
    return node.tag == "tr" and name in before and name not in now
