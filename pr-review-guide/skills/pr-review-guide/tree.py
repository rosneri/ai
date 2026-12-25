"""A small tree of HTML: read it, change it, write it. For content that this tool's own format allows."""
from __future__ import annotations

import html
from html.parser import HTMLParser
from typing import Callable, Iterator, Union

VOID = {"br", "hr", "img", "col", "wbr", "input", "meta", "link"}
# A new one of these ends the one before it, as in a browser.
ENDS = {"li": {"li"}, "tr": {"tr", "td", "th"}, "td": {"td", "th"}, "th": {"td", "th"}, "p": {"p"}, "dt": {"dt", "dd"}, "dd": {"dt", "dd"}}
SCOPE = {"ul", "ol", "table", "section", "article", "details", "div", "dl", "main"}


class Node:
    def __init__(self, tag: str, attrs: dict[str, str] | None = None, *children: Child) -> None:
        self.tag = tag
        self.attrs = attrs or {}
        self.children: list[Child] = list(children)

    def get(self, name: str, otherwise: str = "") -> str:
        return self.attrs.get(name, otherwise)

    def classes(self) -> list[str]:
        return self.get("class").split()

    def walk(self) -> Iterator[Node]:
        """This node and every node in it."""
        yield self
        for child in list(self.children):
            if isinstance(child, Node):
                yield from child.walk()

    def nodes(self, *tags: str) -> list[Node]:
        """The nodes directly in this one."""
        return [one for one in self.children if isinstance(one, Node) and (not tags or one.tag in tags)]

    def first(self, *tags: str) -> Node | None:
        return next((node for node in self.walk() if node is not self and node.tag in tags), None)

    def text(self) -> str:
        return "".join(child if isinstance(child, str) else child.text() for child in self.children)

    def add(self, *children: Child) -> Node:
        self.children += children
        return self


Child = Union[Node, str]


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("")
        self.open = [self.root]
        self.problems: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ends = ENDS.get(tag, set())
        while self.open[-1].tag in ends:
            self.open.pop()
        node = Node(tag, {name: value or "" for name, value in attrs})
        self.open[-1].add(node)
        if tag not in VOID:
            self.open.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.open.pop()

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        for depth in range(len(self.open) - 1, 0, -1):
            if self.open[depth].tag == tag:
                left = [node.tag for node in self.open[depth + 1 :] if node.tag not in ENDS]
                if left:
                    self.problems.append(f"</{tag}> on line {self.getpos()[0]} closes an open <{left[-1]}>")
                del self.open[depth:]
                return
            if self.open[depth].tag in SCOPE and tag not in SCOPE:
                break
        self.problems.append(f"</{tag}> on line {self.getpos()[0]} closes nothing")

    def handle_data(self, data: str) -> None:
        self.open[-1].add(data)


def read(text: str) -> tuple[Node, list[str]]:
    """The tree, and what is wrong with the tags. Comments are left out."""
    reader = _Reader()
    reader.feed(text)
    reader.close()
    left = [node.tag for node in reader.open[1:] if node.tag not in ENDS]
    return reader.root, reader.problems + [f"<{tag}> is never closed" for tag in left]


def write(child: Child) -> str:
    if isinstance(child, str):
        return html.escape(child, quote=False)
    inside = "".join(map(write, child.children))
    if not child.tag:
        return inside
    attrs = "".join(f' {name}="{html.escape(value)}"' for name, value in child.attrs.items())
    return f"<{child.tag}{attrs}>" + ("" if child.tag in VOID else f"{inside}</{child.tag}>")


def change(node: Node, how: Callable[[Node], Child | list[Child]]) -> None:
    """Replace every node in this one by what `how` gives for it, the inner ones first."""
    changed: list[Child] = []
    for child in node.children:
        if isinstance(child, Node):
            change(child, how)
            result = how(child)
            changed += result if isinstance(result, list) else [result]
        else:
            changed.append(child)
    node.children = changed
