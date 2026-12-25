"""The short form of a guide that Claude writes: a new one, or the one of the last run brought up to date."""
from __future__ import annotations

import html
import re
from dataclasses import replace

import tree
from content import COMMA, SECTIONS, WALKS, Code, digest, places_of
from guides import SKILL
from shape import NEEDS, parts_of
from source import NoCode, Place, file_lines, find_lines
from tree import Node

MANY = 40  # Above this number of files, the draft lists folders.
CLOSE = 10  # At most this many files are put under Read closely, the largest changes first.
WAY_BACK = """  <!-- What data, links and settings stay behind, and how somebody gets the removed part back. -->
  <section id="wayback" data-title="What is left, and the way back">
    <ul>
      <li data-how="guess">…</li>
    </ul>
  </section>
"""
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


def closely(files: list[dict]) -> list[str]:
    """The files that probably decide the pull request, the largest changes first."""
    size = {file["path"]: file["added"] + file["removed"] for file in files if file["kind"] == "source"}
    size = size or {file["path"]: file["added"] + file["removed"] for file in files if file["kind"] != "generated"}
    largest = sorted(size, key=lambda path: -size[path])[:CLOSE]
    return [path for path in largest if size[path] > FEW] or largest


def reason_for(file: dict) -> str:
    """What the script knows about a file that needs no reading. Empty when Claude has to say it."""
    if file["kind"] == "generated":
        return "Written by a program, by its name or by a mark in it."
    if file["added"] or file["removed"]:
        return ""
    if file["state"] == "moved":
        return f"Only moved from {file['was']}, not one line is different."
    return "A picture or another file without lines of text." if file.get("binary") else "No line of it changes."


def rows_for(files: list[dict], first: list[str], many: bool) -> tuple[str, str]:
    """An article for each file to read closely, and a row for each other one. Claude moves them and writes the reasons."""
    tiers = {"source": "skim", "tests": "skim", "other": "skim", "generated": "skip"}
    names: dict[str, dict[str, set[str]]] = {"skim": {}, "skip": {}}
    here = {file["path"]: "old:" if file["state"] == "deleted" else "" for file in files}
    first = [path for path in first if path in here]
    for file in files:
        name = file["path"]
        if name in first:
            continue
        still = not file["added"] and not file["removed"]  # Only moved, or a picture.
        if (still or many and file["kind"] != "source") and folder_of(name):
            name = f"{folder_of(name)}/*"
        tier = "skip" if still else tiers[file["kind"]]
        if tier == "skim" or name in names["skim"]:  # A folder stands in one table.
            tier = "skim"
            names["skim"].setdefault(name, set()).update(names["skip"].pop(name, ()))
        names[tier].setdefault(name, set()).add(reason_for(file))
    articles = "\n".join(
        f'    <article data-file="{html.escape(path)}">\n      <p>…</p>\n      <ul>\n        <li data-at="{here[path]}{html.escape(path)}:1-9">…</li>\n      </ul>\n    </article>'
        for path in first
    )
    tables = "\n".join(
        f'    <table data-tier="{tier}">\n'
        + "\n".join(
            f'      <tr data-file="{html.escape(name)}"><td>{html.escape(reasons.copy().pop()) if len(reasons) == 1 and all(reasons) else "…"}</td></tr>'
            for name, reasons in rows.items()
        )
        + "\n    </table>"
        for tier, rows in names.items()
        if rows
    )
    return articles, tables


def without(text: str, name: str) -> str:
    return re.sub(rf'(?:  <!-- [^\n]* -->\n)?  <section id="{name}"(?: [^>]*)?>\n.*?\n  </section>\n|(?:  <!-- [^\n]* -->\n)?  <section id="{name}"[^>]*>[^\n]*</section>\n', "", text, flags=re.S)


def new(facts: dict) -> str:
    """An empty draft with the parts that a guide of this shape has."""
    text = (SKILL / "content.html").read_text(encoding="utf-8")
    files = facts["files"]
    first = closely(files)
    many = len(files) > MANY
    parts = ""
    if facts["parts"]:
        for number, (name, inside) in enumerate(parts_of(files), 1):
            articles, tables = rows_for(inside, first, many)
            parts += f"""  <section id="part-{number}" data-part="{html.escape(name)}">
    <p>…</p>
    <article id="matters-…" data-risk="medium" data-kind="Business logic" data-how="seen" data-at="path:12" data-tests="none: …">
      <h4>…</h4>
      <ul>
        <li>…</li>
      </ul>
      <pre data-at="path:12-20"></pre>
    </article>
{articles}
{tables}
  </section>
"""
        text = without(without(text, "matters"), "files")
    articles, tables = rows_for(files, first, many)
    asked = {*NEEDS[facts["shape"]], "rcomments", "suggestions"}
    for name in {*WALKS, *SECTIONS} - asked:
        text = without(text, name)
    if facts["shape"] == "short":
        text = re.sub(r"      <figure>.*?</figure>\n|      <details>.*?</details>\n", "", text, flags=re.S)
        text = text.replace('data-risk="high"', 'data-risk="…"')
        text = text.replace("  <!-- Background -->\n", "")
    if facts["shape"] == "removal":
        text = text.replace("  <!-- Background -->\n", f"{WAY_BACK}\n  <!-- Background -->\n")
    for name, there in (("ticket", facts["tickets"]), ("description", facts["description"])):
        if not there:  # The page says by itself that there is none.
            text = re.sub(rf' *<ul data-gap="{name}"[^>]*></ul>\n', "", text)
    weaker = "\n".join(f"      <li>{html.escape(one, quote=False)}: …</li>" for one in facts["weaker"][:12])
    if not weaker:
        text = re.sub(r'<ul data-gap="tests">.*?</ul>', '<ul data-gap="tests"></ul>', text, flags=re.S)
    values = {"  {{parts}}\n": parts, "{{files}}": f"\n{articles}\n{tables}\n  ", "      {{weaker}}": weaker}
    values["{{first}}"] = html.escape((first or [files[0]["path"]])[0])
    for name, value in values.items():
        text = text.replace(name, value)
    return re.sub(r"\n\n\n+", "\n\n", text)


def renamed(before: list[dict], now: list[dict]) -> dict[str, str]:
    """Files of the guide that the pull request gave another name since: old name, new name."""
    here = {file["path"] for file in now}
    first = {file.get("was") or file["path"]: file["path"] for file in before}
    return {first[one["was"]]: one["path"] for one in now if one.get("was") in first and first[one["was"]] not in here}


def moved(place: Place, facts: dict, old: Code, names: dict[str, str]) -> Place | None:
    """Where the same lines stand now. None when they are not there as they were."""
    commit = facts["start"] if place.old else facts["head"]
    files = {file["path"]: file for file in facts["files"]}
    path = files.get(place.path, {}).get("was", place.path) if place.old else names.get(place.path, place.path)
    try:
        lines = file_lines(facts["folder"], commit, path)
    except NoCode:
        return None
    if not place.first:
        return replace(place, path=path) if not place.old else place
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
    if not first or first + place.last - place.first > len(lines):
        return None
    return place.at(first) if place.old else replace(place.at(first), path=path)


def from_0_6(main: Node) -> None:
    """A draft of version 0.6.0 in the form of this one. What it did not hold is left open."""
    for section in main.nodes("section"):
        if section.get("id") == "tldr":
            words = " ".join(" ".join(one.text().split()) for one in section.walk() if one.tag == "li")
            section.children = [Node("p", {}, words), Node("p", {"data-item": "…"}, "…"), Node("p", {"data-file": "…"}, "…")]
        if section.get("id") == "notread":
            section.attrs["id"] = "missing"
            rows = [one for child in section.nodes() for one in (child.nodes("li") if child.tag in ("ul", "ol") else [Node("li", {}, *child.children)])]
            section.children = [Node("ul", {"data-gap": name, "data-none": "…"}) for name in ("description", "ticket", "tests")]
            section.add(Node("ul", {"data-gap": "unread"}, *rows))
        if section.get("id") == "files":
            for table in [one for one in section.nodes("table") if one.get("data-tier") == "close"]:
                at = section.children.index(table)
                rows = [row for row in table.walk() if row.tag == "tr" and row.nodes("td")]
                section.children[at : at + 1] = [close_article(row) for row in rows]


def close_article(row: Node) -> Node:
    why, *look = row.nodes("td")
    notes = [Node("li", {}, *cell.children) for cell in look]
    return Node("article", row.attrs, Node("p", {}, *why.children), Node("ul", {}, *notes))


def complete(main: Node, facts: dict) -> list[str]:
    """Adds the parts that a guide of this shape has and this draft has not. They are empty. Gives their names."""
    have = {one.get("id") for one in main.nodes("section")}
    divided = any(one.get("data-part") for one in main.nodes("section"))
    empty = tree.read(new({**facts, "parts": False}))[0].first("main")
    added = []
    for section in empty.nodes("section"):
        name = section.get("id")
        if name in have or name not in NEEDS[facts["shape"]] or divided and name in ("matters", "files"):
            continue
        main.add(section, "\n")
        added.append(name)
    return added


def update(record: dict, facts: dict) -> tuple[str, list[str]]:
    """The draft of the last run with its places on the new commit, and what Claude has to look at."""
    root, _problems = tree.read(record["draft"])
    main = root.first("main") or root
    if "shape" not in record:
        from_0_6(main)
    complete(main, facts)
    old = Code({**facts, "files": record["files"]}, record["code"])
    before = {file["path"]: file["own"] for file in record["files"]}
    names = renamed(record["files"], facts["files"])
    now = {file["path"]: file["own"] for file in facts["files"]}
    look: list[str] = []
    for node in root.walk():
        for attribute in ("data-at", "data-tests"):
            said = node.get(attribute)
            if not said or attribute == "data-tests" and re.match(r"(none|not needed)\s*:", said, re.I):
                continue
            try:
                places = places_of(node) if attribute == "data-at" else [Place.read(one) for one in COMMA.split(said)]
            except NoCode:
                continue
            now_at = []
            for place in places:
                found = moved(place, facts, old, names)
                now_at.append(("old:" if place.old else "") + str(found or place))
                if not found:
                    node.attrs["data-lost"] = "the code changed here"
                    look.append(str(place))
            node.attrs[attribute] = ", ".join(now_at)
            if attribute == "data-at":
                node.attrs.pop("data-side", None)
        name = node.get("data-file")
        if name in names:
            node.attrs.update({"data-file": names[name], "data-lost": "the file has a new name"})
        elif name in before and name in now and before[name] != now[name]:
            node.attrs["data-lost"] = "the change to this file is different now"
    tree.change(root, lambda node: [] if is_gone(node, before, now) else node)
    text = tree.write(root)
    return re.sub(r"\n\s*\n+", "\n", text), look


def is_gone(node: Node, before: dict, now: dict) -> bool:
    """A row for a file that the pull request does not touch any more."""
    name = node.get("data-file")
    return node.tag in ("tr", "article") and name in before and name not in now
