"""What a guide for this pull request needs: how long it is, which parts it has, and hints that a script can give."""
from __future__ import annotations

import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

from source import NoCode, Row, rows_of

SHORT = 20  # Under this many changed lines, the guide is one page.
LINES, FILES = 1500, 60  # Above one of these, it is divided into parts.
PART_LINES, PART_FILES, MOST_PARTS = 500, 20, 8

DOCUMENTS = (".md", ".mdx", ".rst", ".txt", ".adoc", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".pdf")
ALWAYS = {"tldr", "matters", "files", "missing"}
# The parts of the draft that each shape has. The others can be added.
NEEDS = {
    "short": ALWAYS,
    "documents": ALWAYS | {"why", "risks", "rcomments"},
    "removal": ALWAYS | {"why", "risks", "rcomments", "impact", "api"},
    "full": ALWAYS
    | {"why", "risks", "overcomplication", "overengineering", "rcomments", "impact", "lesson", "story", "technical", "journey", "arch", "data", "modules", "api"},
}


def lines_in(files: list[dict]) -> int:
    """Changed lines, without what a program wrote."""
    return sum(file["added"] + file["removed"] for file in files if file["kind"] != "generated")


def shape_of(files: list[dict], full: bool = False) -> str:
    written = [file for file in files if file["kind"] != "generated"]
    if full:
        return "full"
    if lines_in(files) < SHORT:
        return "short"
    if all(file["path"].lower().endswith(DOCUMENTS) for file in written):
        return "documents"
    if sum(file["added"] for file in written) * 20 <= sum(file["removed"] for file in written):
        return "removal"
    return "full"


def in_parts(files: list[dict]) -> bool:
    return lines_in(files) > LINES or sum(file["kind"] != "generated" for file in files) > FILES


def parts_of(files: list[dict]) -> list[tuple[str, list[dict]]]:
    """The files by folder, in groups that can be read one at a time. The one with the most source code comes first."""

    def split(name: str, these: list[dict], depth: int) -> list[tuple[str, list[dict]]]:
        folders: dict[str, list[dict]] = defaultdict(list)
        for file in these:
            pieces = file["path"].split("/")
            folders["/".join(pieces[: depth + 1]) if len(pieces) > depth + 1 else name].append(file)
        small = lines_in(these) <= PART_LINES and len(these) <= PART_FILES
        if small or not any(folder != name for folder in folders):
            return [(name, these)]
        return [one for folder, inside in folders.items() for one in (split(folder, inside, depth + 1) if folder != name else [(name, inside)])]

    groups = split("", files, 0)

    def source(group: tuple[str, list[dict]]) -> int:
        return lines_in([file for file in group[1] if file["kind"] == "source"])

    groups.sort(key=lambda group: (-source(group), -lines_in(group[1])))
    rest = [group for group in groups[1:] if lines_in(group[1]) < 40] + groups[1:][MOST_PARTS - 2 :]
    kept = [group for group in groups if not any(group is one for one in rest)]
    others = [file for file in files if any(file in group for _name, group in rest)]
    return [(name or "The top folder", these) for name, these in kept] + ([("Everything else", others)] if others else [])


def rows_in(facts: dict, file: dict) -> tuple[Row, ...]:
    try:
        return rows_of(facts["folder"], facts["start"], facts["head"], file["path"], file.get("was", ""))
    except NoCode:
        return ()


def moves_in(facts: dict) -> list[dict]:
    """Blocks of lines that left one place and stand unchanged in another."""
    files = [file for file in facts["files"] if file["kind"] != "generated" and not file.get("binary")]
    with ThreadPoolExecutor(8) as pool:  # Each waits for git.
        changed = dict(zip((file["path"] for file in files), pool.map(lambda file: rows_in(facts, file), files)))
    left: dict[str, list[tuple[str, int]]] = defaultdict(list)
    gone: dict[str, list[Row]] = {}
    for path, rows in changed.items():
        gone[path] = [row for row in rows if row.sign == "-"]
        for at, row in enumerate(gone[path]):
            if row.text.strip():
                left[row.text.strip()].append((path, at))
    found, used = [], set()
    looks = 300_000  # Lines to compare at most. A file of equal lines has too many ways to match.
    for path, rows in changed.items():
        new = [row for row in rows if row.sign == "+"]
        at = 0
        while at < len(new):
            best: tuple[int, str, int] = (0, "", 0)
            begins = looks > 0 and any(map(str.isalnum, new[at].text))
            for other, start in left.get(new[at].text.strip(), ())[:50] if begins else ():
                size, letters = 0, 0
                while (
                    at + size < len(new)
                    and start + size < len(gone[other])
                    and (other, start + size) not in used
                    and new[at + size].text.strip() == gone[other][start + size].text.strip()
                    and new[at + size].after == new[at].after + size
                    and gone[other][start + size].before == gone[other][start].before + size
                ):
                    letters += sum(map(str.isalnum, new[at + size].text))
                    size += 1
                looks -= size + 1
                if size >= 4 and letters >= 60:
                    best = max(best, (size, other, start))
            size, other, start = best
            if size:
                used.update((other, start + one) for one in range(size))
                block = {"path": path, "first": new[at].after, "last": new[at].after + size - 1}
                same = all(new[at + one].text.rstrip() == gone[other][start + one].text.rstrip() for one in range(size))
                block["indented"] = not same  # In Python that can mean another condition around it.
                found.append({**block, "from": other, "line": gone[other][start].before})
            at += size or 1
    return found


TEST = re.compile(r"\b(?:it|test|scenario)(?:\.\w+)*\s*\(|\bdef test_|@Test\b|\bfunc Test|#\[test\]")
CHECK = re.compile(r"\b(?:expect|assert\w*)\b")
SKIP = re.compile(
    r"\b(?:it|test|describe|suite)\.(?:skip|only|todo|fixme)\b|\bx(?:it|describe)\(|@(?:Ignore|Disabled)\b|"
    r"\bmark\.(?:skip|xfail)|\bunittest\.skip|\bt\.Skip\("
)


def weaker_tests(facts: dict) -> list[str]:
    """Where tests were removed, switched off, or check less than before."""
    out = []
    for file in (one for one in facts["files"] if one["kind"] == "tests"):
        rows = rows_in(facts, file)
        new = [row for row in rows if row.sign == "+"]
        old = [row for row in rows if row.sign == "-"]
        same = {row.text.strip() for row in new} & {row.text.strip() for row in old}
        new = [row for row in new if row.text.strip() not in same]
        old = [row for row in old if row.text.strip() not in same]
        if file["state"] == "deleted":
            tests = sum(bool(TEST.search(row.text)) for row in old)
            out.append(f"{file['path']}: the file is deleted" + (f", it had {tests} tests" if tests else ""))
            continue
        for what, sign in (("tests", TEST), ("checks", CHECK)):
            gone, came = (sum(bool(sign.search(row.text)) for row in side) for side in (old, new))
            if gone > came:
                out.append(f"{file['path']}: {gone} {what} removed, {came} added")
        out += [f"{file['path']}:{row.after}: {row.text.strip()[:80]}" for row in new if SKIP.search(row.text)]
    return out
