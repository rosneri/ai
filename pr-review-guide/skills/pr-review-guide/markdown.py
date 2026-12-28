"""The Markdown view of a guide, for agents: what the page shows, in the same order, with the same addresses."""
from __future__ import annotations

import re
from typing import Callable

import tree
from content import slug, squeeze
from protect import protect
from tree import Node

RANK = {"high": 0, "medium": 1, "low": 2, "info": 3}
WALKS = {"lesson": "Lesson", "story": "Story", "technical": "Technical"}
NEWS = {"new": "New", "changed": "Changed", "settled": "Settled"}
LEFT_OUT = {"script", "style", "button", "svg"}


def has(node: Node, name: str) -> bool:
    return name in node.classes()


def title_of(node: Node) -> str:
    """The name of an item, as the page makes it."""
    named = {"div": "h4", "section": "h2", "tr": "td", "details": "summary"}.get(node.tag, "")
    found = node.first(named) or node

    def words(one: Node) -> str:
        if {"chip", "who", "filesize"} & set(one.classes()):
            return ""
        return "".join(child if isinstance(child, str) else words(child) for child in one.children)

    return squeeze(words(found))[:160]


def rank(item: Node) -> int:
    chip = next((node for node in item.walk() if has(node, "chip")), None)
    levels = [item.get("data-severity"), *(chip.classes() if chip else [])]
    return next((RANK[level] for level in levels if level in RANK), 4)


def in_order(parent: Node, wanted: Callable[[Node], bool]) -> None:
    """The most important items first. What stands between them stays where it is."""
    places = [at for at, one in enumerate(parent.children) if isinstance(one, Node) and wanted(one)]
    items = sorted((parent.children[at] for at in places), key=rank)
    for at, item in zip(places, items):
        parent.children[at] = item


def as_shown(main: Node) -> None:
    """The order and the addresses that order.js gives when the page opens."""
    ids = {node.get("id") for node in main.walk()}
    parts = [node for node in main.walk() if node.tag == "details" and has(node, "sec") or has(node, "walk")]
    for part in parts:
        if part.get("id") in ("matters", "risks", "overcomplication", "overengineering", "suggestions") or has(part, "part"):
            in_order(part, lambda node: has(node, "card") and not has(node, "file"))
        rows = [node for node in part.walk() if node.tag == "tr" and node.nodes("td")] if part.get("id") == "impact" else []
        for parent in [node for node in part.walk() if part.get("id") == "impact" and any(row in node.children for row in rows)]:
            in_order(parent, lambda node: node in rows)
        items = [node for node in part.walk() if has(node, "step") or has(node, "card") and node.first("h4")] + rows
        for item in items:
            if item.get("id"):
                continue
            start = f"{part.get('id')}-{slug(title_of(item)) or 'untitled'}"
            name, number = start, 2
            while name in ids:
                name, number = f"{start}-{number}", number + 1
            ids.add(name)
            item.attrs["id"] = name
    apart = [node for node in main.nodes("details") if "data-na" in node.attrs]
    main.children = [child for child in main.children if child not in apart] + apart


class Writer:
    def __init__(self, link: Callable[[str], str]) -> None:
        self.link = link  # Gives an address in another guide its Markdown view.

    def inline(self, node: Node) -> str:
        out = []
        for child in node.children:
            if isinstance(child, str):
                out.append(re.sub(r"\s+", " ", child))
            elif child.tag in LEFT_OUT:
                continue
            elif child.tag == "br":
                out.append(" ")
            elif child.tag == "code":
                text = squeeze(child.text())
                fence = "`" * (1 + max(map(len, re.findall(r"`+", text)), default=0))
                out.append(f"{fence}{text}{fence}" if text else "")
            elif child.tag == "a" and child.get("href"):
                out.append(f"[{self.inline(child).strip() or child.get('href')}]({self.link(child.get('href'))}) ")
            elif has(child, "chip") or has(child, "how"):
                out.append(f"[{squeeze(child.text())}] ")
            elif has(child, "legend"):
                out.append(f" ({', '.join(self.inline(one).strip() for one in child.nodes('span'))})")
            elif child.tag == "q":
                out.append(f"“{self.inline(child).strip()}”")
            elif child.tag in ("b", "strong"):
                out.append(f"**{self.inline(child).strip()}**")
            elif child.tag in ("ul", "ol"):
                out.append(" " + "; ".join(self.inline(item).strip() for item in child.nodes("li")) + " ")
            elif child.tag in ("div", "p", "summary", "details", "figure"):
                out.append(f" {self.inline(child).strip()} ")
            else:
                out.append(self.inline(child))
        return "".join(out)

    def line(self, node: Node) -> str:
        return re.sub(r" +([,;:)]|\.(?= |$))", r"\1", squeeze(self.inline(node)))

    def anchor(self, node: Node) -> str:
        mark = NEWS.get(node.get("data-news"), "")
        name = f'<a id="{node.get("id")}"></a>' if node.get("id") else ""
        return name + (f" {mark}: " if mark else " " if name else "")

    def points(self, node: Node, depth: int = 0) -> list[str]:
        lines = []
        for number, item in enumerate(node.nodes("li"), 1):
            sign = f"{number}." if node.tag == "ol" else "-"
            inner = [child for child in item.children if isinstance(child, Node) and child.tag in ("ul", "ol")]
            code = [child for child in item.children if isinstance(child, Node) and child.first("pre")]
            plain = Node("li", {}, *(child for child in item.children if child not in inner + code))
            changed = " (changed)" if "data-fresh" in item.attrs else ""
            lines.append(f"{'  ' * depth}{sign} {self.line(plain)}{changed}")
            for one in code:
                lines += ["  " * depth + "   " + row for part in self.blocks(one) for row in part.split("\n")]
            for one in inner:
                lines += self.points(one, depth + 1)
        return lines

    def table(self, node: Node) -> str:
        rows = []
        for row in (one for one in node.walk() if one.tag == "tr"):
            cells = [self.line(cell).replace("|", "\\|") for cell in row.nodes("td", "th")]
            if cells:
                cells[0] = self.anchor(row) + cells[0]
                rows.append(cells)
        if not rows:
            return ""
        width = max(map(len, rows))
        rows = [row + [""] * (width - len(row)) for row in rows]
        rows.insert(1, ["---"] * width)
        return "\n".join("| " + " | ".join(row) + " |" for row in rows)

    def code(self, node: Node) -> str:
        body = node.text().strip("\n")
        inner = node.first("code")
        name = "mermaid" if has(node, "mermaid") else inner.get("data-lang") if inner else ""
        # Longer than any run of backticks in the code, so the code cannot end the block.
        fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", body)), default=0))
        return f"{fence}{name}\n{body}\n{fence}"

    def blocks(self, node: Node, level: int = 2) -> list[str]:
        """The parts of a node, one text for each paragraph."""
        out: list[str] = []
        words: list[tree.Child] = []

        def flush() -> None:
            text = self.line(Node("p", {}, *words))
            words.clear()
            if text:
                out.append(text)

        for child in node.children:
            if isinstance(child, str) or child.tag in ("a", "b", "code", "span", "em", "strong", "i", "q", "br", "mark"):
                words.append(child)
                continue
            flush()
            if child.tag in LEFT_OUT:
                continue
            if child.tag == "pre":
                out.append(self.code(child))
            elif child.tag in ("ul", "ol"):
                out.append("\n".join(self.points(child)))
            elif child.tag == "table":
                out.append(self.table(child))
            elif child.tag in ("h1", "h2", "h3", "h4"):
                out.append("#" * (level + 1) + f" {self.line(child)}")
            elif child.tag == "figcaption":
                out.append(f"_{self.line(child)}_")
            elif child.tag == "blockquote":
                out.append("> " + self.line(child))
            elif has(child, "bar"):
                continue  # The numbers next to it say the same.
            elif child.tag == "dl":
                cells = child.nodes("dt", "dd")
                out.append("\n".join(f"- **{self.line(name)}**: {self.line(value)}" for name, value in zip(cells[::2], cells[1::2])))
            elif child.tag == "details" and has(child, "sec"):
                title = child.first("summary")
                rest = Node("div", {}, *(one for one in child.children if one is not title))
                out += [f"## {self.anchor(child)}{self.line(title) if title else ''}", *self.blocks(rest, 2)]
            elif child.tag == "details":
                title = child.first("summary")
                rest = Node("div", {}, *(one for one in child.children if one is not title))
                out += [f"**{self.line(title)}**" if title else "", *self.blocks(rest, level)]
            elif has(child, "walk"):
                out += [f"## {self.anchor(child)}{WALKS.get(child.get('id'), child.get('id'))}", *self.blocks(child, 2)]
            elif child.get("id") and (has(child, "step") or has(child, "card")):
                inner = self.blocks(child, level)
                at = next((at for at, text in enumerate(inner) if text.startswith("#")), None)
                if at is None:
                    out += [self.anchor(child).strip(), *inner]
                else:
                    signs, _space, title = inner[at].partition(" ")
                    inner[at] = f"{signs} {self.anchor(child)}{title}"
                    out += inner
            elif child.tag == "p" or has(child, "meta") or has(child, "jump"):
                out.append(self.line(child))
            else:
                out += self.blocks(child, level)
        flush()
        return [text for text in out if text]


def view(review: str, link: Callable[[str], str] = lambda href: href) -> str:
    """The Markdown of a review: everything in <main>, without the title."""
    root, _problems = tree.read(protect(review)[0])
    main = root.first("main") or root
    as_shown(main)
    main.children = [child for child in main.children if not (isinstance(child, Node) and child.tag == "h1")]
    return "\n\n".join(Writer(link).blocks(main)) + "\n"
