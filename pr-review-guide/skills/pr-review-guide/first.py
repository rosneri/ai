"""The first screen of a guide: what the pull request does, its size, its main risk, where to start and how long it takes."""
from __future__ import annotations

import math

import tree
from tree import Node

WORDS, DRAWINGS, LINES = 200, 5, 30  # Read in a minute.


def number(count: int) -> str:
    return f"{count:,}"


def some(count: int, one: str, more: str = "") -> str:
    return f"{number(count)} {one if count == 1 else more or one + 's'}"


def lines_of(added: int, removed: int) -> list[tree.Child]:
    # A minus sign is as wide as the plus.
    return [Node("span", {"class": "add"}, f"+{number(added)}"), " ", Node("span", {"class": "del"}, f"\u2212{number(removed)}")]


def header(facts: dict) -> list[tree.Child]:
    state = {"open": "Open", "draft": "Draft", "merged": "Merged", "closed": "Closed, not merged"}.get(
        facts["state"], "No pull request yet"
    )
    name = f"{facts['repo']} #{facts['number']}" if facts["number"] else facts["repo"] or "local repository"
    bits: list[tree.Child] = [Node("a", {"href": facts["url"]}, name) if facts["url"] else name, f" · {state}"]
    if facts["author"]:
        bits.append(f" · by {facts['author']}")
    if facts["target"]:
        bits.append(f" · {facts['target']} ← {facts['fork'] + ':' if facts['fork'] else ''}{facts['branch']}")
    else:
        bits.append(f" · {facts['branch']}")
    bits.append(f" · {some(len(facts['commits']), 'commit')}")
    covers = Node(
        "div",
        {"class": "meta covers"},
        "Covers commit ",
        Node("code", {"title": facts["head"]}, facts["head"][:10]),
        f". Last checked {facts['read'][:10]}.",
    )
    return [Node("h1", {}, facts["title"]), Node("div", {"class": "meta"}, *bits), covers]


def counted(facts: dict) -> list[int]:
    """Files, lines added and lines removed, without generated files."""
    return [sum(row[at] for kind, row in facts["size"].items() if kind != "generated") for at in range(3)]


def size(facts: dict) -> list[tree.Child]:
    """The size, as a bar and as numbers."""
    by = facts["size"]
    kinds = [("s-src", "source", by["source"]), ("s-test", "tests", by["tests"]), ("s-other", "settings and documents", by["other"])]
    kinds = [one for one in kinds if one[2][0]]
    lines = sum(row[1] + row[2] for _name, _title, row in kinds)
    total = counted(facts)
    out: list[tree.Child] = [f"{some(total[0], 'file')}, ", *lines_of(total[1], total[2]), " lines"]
    made = by["generated"]
    if made[0]:
        out.append(f". {some(made[0], 'generated file')} not counted")
    if lines:
        share = {name: 100 * (row[1] + row[2]) / lines for name, _title, row in kinds}
        parts = (Node("span", {"class": name, "style": f"width: {part:.1f}%"}) for name, part in share.items())
        out.append(Node("div", {"class": "bar", "aria-hidden": "true"}, *parts))
        legend = Node("div", {"class": "legend"})
        for name, title, row in kinds:
            words = f"{share[name]:.0f}% {title}, {some(row[0], 'file')} "
            legend.add(Node("span", {}, Node("i", {"class": f"dot {name}"}), words, *lines_of(row[1], row[2])), " ")
        out.append(legend)
    moved = sum(block["last"] - block["first"] + 1 for block in facts.get("moves", []) if not block.get("indented"))
    if moved:
        out.append(Node("div", {"class": "note"}, f"{some(moved, 'line')} only moved to another place."))
    return out


def minutes(*parts: Node) -> int:
    """How long it takes to read this, and to look at its code."""
    words = drawings = code = 0

    def count(node: Node) -> None:
        nonlocal words, drawings, code
        classes = node.classes()
        if node.tag == "pre" and "mermaid" in classes or "mini" in classes:
            drawings += 1
        elif node.tag == "pre":
            lines = node.text().rstrip("\n").split("\n")
            gone = sum(line.startswith("-") for line in lines) if any(one.get("data-lang") == "diff" for one in node.walk()) else 0
            code += len(lines) - gone + gone / 3  # What is gone is looked at, not studied.
        elif node.tag == "summary" or "basis" in classes:
            pass
        else:
            for child in node.children:
                if isinstance(child, str):
                    words += len(child.split())
                else:
                    count(child)

    for part in parts:
        count(part)
    return max(1, math.ceil(words / WORDS + drawings / DRAWINGS + code / LINES))


def screen(rows: list[tuple[str, list[tree.Child]]]) -> Node:
    points = Node("dl", {"class": "points"})
    for title, value in rows:
        points.add(Node("dt", {}, title), Node("dd", {}, *value))
    return Node("section", {"id": "start"}, points)
