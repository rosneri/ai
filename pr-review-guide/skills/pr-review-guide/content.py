"""Turn what Claude wrote about a pull request into the review on the page.

Claude writes the content in a short form (content.md). Everything that git or GitHub knows is
added here: the header, sizes, code, line links, risk marks. What does not fit the code is
reported, never guessed.
"""
from __future__ import annotations

import copy
import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable
from urllib.parse import quote

import tree
from source import NoCode, Place, excerpt, file_lines, git, mark
from tree import Node

WALKS = {"lesson": "Lesson", "story": "Story", "technical": "Technical"}
# In the order on the page.
SECTIONS = {
    "tldr": "TL;DR",
    "why": "Why this task",
    "journey": "Journey",
    "impact": "Change impact and risk",
    "matters": "What matters",
    "files": "Where to spend your attention",
    "arch": "Architecture",
    "data": "Data and domain model",
    "modules": "Modules involved",
    "api": "API and settings",
    "risks": "Risks and open questions",
    "rcomments": "Reviewer comments",
    "suggestions": "Suggestions",
    "notread": "Not read",
}
TIERS = {
    "close": ("Read closely", ["File", "Why", "Look for"]),
    "skim": ("Skim", ["File", "Why it is low risk"]),
    "skip": ("Safe to skip", ["File", "Why it is safe"]),
}
RISKS = {"high": "High", "medium": "Medium", "low": "Low", "info": "Info"}
HOW = {
    "said": "The author says so",
    "seen": "Seen in the code",
    "guess": "Inferred by Claude",
    "none": "Not stated",
}
ACTIONS = {
    "ask": "Ask",
    "do-resolve": "Do and resolve",
    "do-rereview": "Do and ask for re-review",
    "reject": "Reject with reason",
    "none": "Nothing to do",
}
LANGUAGES = {
    "ts": "typescript", "tsx": "typescript", "mts": "typescript", "cts": "typescript", "js": "javascript",
    "jsx": "javascript", "mjs": "javascript", "cjs": "javascript", "py": "python", "rb": "ruby", "rs": "rust",
    "kt": "kotlin", "sh": "bash", "bash": "bash", "zsh": "bash", "yml": "yaml", "yaml": "yaml", "md": "markdown",
    "html": "xml", "vue": "xml", "svelte": "xml", "cs": "csharp", "h": "c", "hpp": "cpp", "cc": "cpp",
}  # fmt: skip


def slug(text: str) -> str:
    return re.sub(r"[\W_]+", "-", text.lower()).strip("-")[:60]


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "surrogateescape")).hexdigest()[:12]


def squeeze(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class Code:
    """The code that a guide shows. Read from git once, then kept in the guide."""

    def __init__(self, facts: dict, kept: dict | None = None) -> None:
        self.facts = facts
        self.kept: dict[str, list] = dict(kept or {})
        self.files = {file["path"]: file for file in facts["files"]}

    def key(self, place: Place) -> str:
        return ("old " if place.old else "") + str(place)

    def was(self, path: str) -> str:
        return self.files.get(path, {}).get("was", "")

    def commit(self, place: Place) -> str:
        return self.facts["start"] if place.old else self.facts["head"]

    def shown(self, place: Place) -> tuple[bool, str]:
        """The lines to show, and whether they are a diff."""
        key = "code " + self.key(place)
        if key not in self.kept:
            facts = self.facts
            diff, text = excerpt(facts["folder"], facts["start"], facts["head"], place, self.was(place.path))
            self.kept[key] = [diff, text]
        diff, text = self.kept[key]
        return bool(diff), text

    def check(self, place: Place) -> None:
        """Raises NoCode when the file or the line is not in the code."""
        key = "line " + self.key(place)
        if key in self.kept:
            return
        path = (self.was(place.path) or place.path) if place.old else place.path
        if self.files.get(place.path, {}).get("binary") and not place.first:
            self.kept[key] = ["", ""]
            return
        lines = file_lines(self.facts["folder"], self.commit(place), path)
        if place.last > len(lines):
            raise NoCode(f"{place.path} has {len(lines)} lines, not {place.last}")
        words = "\n".join(lines[place.first - 1 : place.last]) if place.first else ""
        self.kept[key] = [mark(lines, place.first) if place.first else "", digest(words)]

    def find(self, place: Place, lines: tuple[str, ...]) -> int:
        """Where the code of a place stands in another version of its file. 0 when it is not there as it was."""
        marked, same = self.kept.get("line " + self.key(place), ("", ""))
        size = place.last - place.first + 1
        starts = [at for at in range(1, len(lines) - size + 2) if digest("\n".join(lines[at - 1 : at - 1 + size])) == same]
        # The same words can stand in several places. The lines around them tell which one is meant.
        surely = [at for at in starts if mark(lines, at) == marked]
        if surely:
            return min(surely, key=lambda at: abs(at - place.first))
        return starts[0] if len(starts) == 1 else 0

    def address(self, place: Place) -> str:
        """The place on GitHub. Empty when GitHub does not have this commit."""
        if "\ufffd" in place.path:
            return ""  # The name of the file is not text, so no address has it.
        if not self.facts["repo"] or not self.facts.get("on_github", True):
            return ""
        path = (self.was(place.path) or place.path) if place.old else place.path
        lines = f"#L{place.first}" if place.first else ""
        if place.last > place.first:
            lines += f"-L{place.last}"
        return f"https://github.com/{self.facts['repo']}/blob/{self.commit(place)}/{quote(path)}{lines}"


@dataclass
class Item:
    """A part of the guide that a reader can mark as read and ask about."""

    id: str
    section: str
    title: str
    hash: str
    news: str  # new, changed or settled since an earlier version. Empty when it is as it was
    lines: list[str]  # a mark for each bullet, to show which ones changed
    settled: str
    origin: int  # where it stands in the draft


@dataclass
class Review:
    main: Node
    items: list[Item] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)


def file_ids(paths: Iterable[str]) -> dict[str, str]:
    """An address in the guide for each file."""
    names = {path: "f-" + re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-") for path in paths}
    common = Counter(names.values())
    # An address must not go to another file when one is added, so names that are not clear get a mark of their own.
    unclear = {path for path, name in names.items() if common[name] > 1 or len(name) > 150 or not path.isascii()}
    return {path: f"{name[:150]}-{digest(path)[:6]}" if path in unclear else name for path, name in names.items()}


def matches(pattern: str, path: str) -> bool:
    """A pattern of the file tables. Only * and ? are signs: "app/[id]/*" is a folder with that name."""
    signs = {"*": ".*", "?": "."}
    return re.fullmatch("".join(signs.get(one) or re.escape(one) for one in re.sub(r"\*+", "*", pattern)), path, re.S) is not None


def weight(pattern: str) -> int:
    """How exact a pattern is."""
    return len(re.sub(r"[*?]", "", pattern))


def places_of(node: Node) -> list[Place]:
    """The places that data-at names, with a comma between them."""
    old = node.get("data-side") == "old"
    return [Place.read(one, old) for one in node.get("data-at").split(", ") if one.strip()]


def raw(child: tree.Child) -> str:
    """The text of a diagram. A line break in a label is part of it."""
    if isinstance(child, str):
        return child
    inside = "".join(map(raw, child.children))
    return f"<{child.tag}/>" if child.tag in tree.VOID else f"<{child.tag}>{inside}</{child.tag}>"


def chip(kind: str, text: str) -> Node:
    return Node("span", {"class": f"chip {kind}"}, text)


class Builder:
    def __init__(self, facts: dict, code: Code, before: dict[str, dict] | None = None) -> None:
        self.before = before or {}  # the items of the version before this one
        self.facts = facts
        self.code = code
        self.problems: list[str] = []
        self.items: list[Item] = []
        self.ids: set[str] = set()
        self.reserved: set[str] = set()  # given in the draft
        self.changed: str | None = None
        self.where = ""

    def problem(self, text: str) -> None:
        self.problems.append(f"{self.where}: {text}" if self.where else text)

    # What an item is about, before anything is added to it.
    def mark_of(self, node: Node, *more: str) -> str:
        parts = [self.words_of(node), *more]
        for one in node.walk():
            for place in places_of(one):
                try:
                    if one.tag == "pre":
                        diff, text = self.code.shown(place)
                        parts.append(text.partition("\n")[2] if diff else text)
                    elif place.first:
                        self.code.check(place)
                        parts.append(self.code.kept["line " + self.code.key(place)][1])
                except NoCode:
                    pass
        for line in node.walk():
            if line.tag == "li":
                line.attrs["data-line"] = digest(self.words_of(line))[:8]
        return digest("\0".join(parts))

    @staticmethod
    def words_of(node: Node) -> str:
        """The words and marks of a part, without what can move: line numbers and addresses."""
        plain = copy.deepcopy(node)
        for one in plain.walk():
            for name in ("id", "data-lost", "data-line"):
                one.attrs.pop(name, None)
            if one.get("data-at"):
                one.attrs["data-at"] = ", ".join(place.path for place in places_of(one))
        return squeeze(tree.write(plain))

    def item(self, section: str, title: str, node: Node, source: str, origin: Node, fixed: str = "") -> None:
        title = squeeze(title)
        given = origin.get("id")
        if given and not any(given.startswith(f"{one}-") for one in (section, *SECTIONS)):
            given = f"{section}-{slug(given)}"  # The page has names of its own.
        wanted = fixed or given or f"{section}-{slug(title) or 'untitled'}"
        name, number = wanted, 2
        while name in self.ids or name not in (given, fixed) and name in self.reserved:
            name, number = f"{wanted}-{number}", number + 1
        self.ids.add(name)
        old = self.before.get(name)
        settled = origin.get("data-settled")
        if not self.before:
            news = ""
        elif not old:
            news = "new"
        elif old["hash"] == source:
            news = old["news"]
        else:
            news = "settled" if settled and not old["settled"] else "changed"
        lines = []
        for one in node.walk():
            line = one.attrs.pop("data-line", "")
            if line:
                lines.append(line)
                if old and news and old["hash"] != source and line not in old["lines"]:
                    one.attrs["data-fresh"] = ""
        node.attrs.update({"id": name, "data-hash": source})
        if news:
            node.attrs["data-news"] = news
        self.items.append(Item(name, section, title, source, news, lines, settled, self.origins[id(origin)]))

    # Code and links.
    def link(self, place: Place, text: str = "", kind: str = "file") -> Node:
        attrs = {"class": kind, "data-at": str(place)}
        if place.old:
            attrs["data-side"] = "old"
        try:
            self.code.check(place)
            address = self.code.address(place)
        except NoCode as err:
            self.problem(f"the link to {place} has no code behind it: {err}")
            address = ""
            attrs.pop("data-at")
        if address:
            attrs.update(href=address, target="_blank", rel="noopener")
        return Node("a", attrs, text or str(place) + (" (before)" if place.old else ""))

    def snippet(self, node: Node) -> Node:
        place = places_of(node)[0]
        try:
            diff, text = self.code.shown(place)
        except NoCode as err:
            self.problem(f"the code of {place} cannot be shown: {err}")
            return Node("p", {"class": "note"}, f"The code of {place} could not be read.")
        ending = place.path.rsplit(".", 1)[-1].lower()
        code = Node(
            "code", {"data-lang": "diff" if diff else LANGUAGES.get(ending, ending), "data-file": place.path}, text
        )
        attrs = {"class": "snip", "data-at": str(place)}
        if place.old:
            attrs["data-side"] = "old"
        # The page adds the link to the first line under the code.
        return Node("div", {"class": "snipwrap"}, Node("pre", attrs, code), self.link(place))

    def dress(self, node: Node) -> tree.Child | list[tree.Child]:
        """One node of the short form, as the page shows it."""
        how = node.attrs.pop("data-how", "") if node.tag == "li" else ""
        if node.tag == "pre" and node.get("data-at"):
            return self.snippet(node)
        if node.tag == "pre" and "mermaid" in node.classes():
            node.children = ["".join(map(raw, node.children))]
        elif node.tag == "pre":
            self.problem(f"code without a place: {squeeze(node.text())[:60]!r}. Name it with data-at")
        if node.tag == "a" and node.get("data-at"):
            return self.link(places_of(node)[0], squeeze(node.text()))
        if node.tag == "ul" and not node.get("class"):
            node.attrs["class"] = "pts"
        if node.tag == "figure" and not node.get("class"):
            node.attrs["class"] = "viz"
        if node.tag == "details" and not node.get("class"):
            node.attrs["class"] = "more"
            if not node.nodes("summary"):
                node.children.insert(0, Node("summary", {}, "Details"))
        if how:
            node.children[:0] = [self.how(how, node), " "]
            if node.get("data-at"):
                for place in places_of(node):
                    node.add(" ", self.link(place))
                self.forget_place(node)
        return node

    @staticmethod
    def forget_place(node: Node) -> None:
        for name in ("data-at", "data-side"):
            node.attrs.pop(name, None)

    def how(self, how: str, node: Node) -> Node:
        if how not in HOW:
            self.problem(f"data-how is one of {', '.join(HOW)}, not {how!r}")
            how = "guess"
        if how == "seen" and not node.get("data-at"):
            self.problem(f"“{squeeze(node.text())[:60]}” is seen in the code, but names no place (data-at)")
        return Node("span", {"class": f"how {how}"}, HOW[how])

    def risk(self, node: Node) -> str:
        risk = node.get("data-risk")
        if risk not in RISKS:
            self.problem(f"data-risk is one of {', '.join(RISKS)}, not {risk!r}")
            return "info"
        return risk

    # The parts of the page.
    def walk(self, name: str, source: Node) -> Node:
        steps = []
        for number, step in enumerate(source.nodes("section"), 1):
            title = step.first("h2")
            self.where = f"{WALKS[name]}, step {number}"
            if not title:
                self.problem("no title (h2)")
                continue
            words = re.sub(r"^\d+\.\s+", "", squeeze(title.text()))
            made = self.mark_of(step)
            tree.change(step, self.dress)
            title.children = [f"{number}. {words}"]
            node = Node("section", {"class": "step"}, *step.children)
            self.item(name, words, node, made, step)
            steps.append(node)
        return Node("div", {"class": "walk", "id": name}, *steps)

    def article(self, section: str, source: Node) -> Node:
        title = source.first("h4")
        words = squeeze(title.text()) if title else ""
        self.where = f"{SECTIONS.get(section, section)}, {words or 'an item without a title'}"
        if not title:
            self.problem("no title (h4)")
            title = Node("h4")
        risk = self.risk(source)
        made = self.mark_of(source)
        for one in source.walk():  # What was not done is not in the code.
            if one.tag == "li" and not one.get("data-how") and squeeze(one.text()).startswith("Alternative"):
                one.attrs["data-how"] = "guess"
        places = places_of(source)
        sure = self.how(source.get("data-how") or "guess", source)
        if not source.get("data-how"):
            self.problem("how sure is it? (data-how: said, seen or guess)")
        body = [child for child in source.children if child is not title]
        holder = Node("", {}, *body)
        tree.change(holder, self.dress)
        kind = source.get("data-kind")
        heading = Node("h4", {}, chip(risk, RISKS[risk]), " ", f"{kind}: {words}" if kind else words)
        basis = Node("p", {"class": "basis"}, sure)
        for place in places:
            basis.add(" ", self.link(place))
        attrs = {"class": "card", "data-risk": risk}
        for name in ("data-settled", "data-node"):
            if source.get(name):
                attrs[name] = source.get(name)
        if section == "rcomments":
            attrs["class"] += " rc"
            action = source.get("data-action")
            if action not in ACTIONS:
                self.problem(f"data-action is one of {', '.join(ACTIONS)}, not {action!r}")
                action = "none"
            attrs["data-action"] = action
            said = next((one for one in self.facts["comments"] if one["id"] == source.get("data-comment")), None)
            if said:
                who = f"{said['who']} ({'bot' if said['bot'] else 'human'})"
                heading.add(" ", Node("span", {"class": "who"}, who + (", outdated" if said["outdated"] else "")))
                basis.add(" ", Node("a", {"href": said["url"]}, "Open comment"))
            else:
                self.problem("data-comment does not name a comment of this pull request")
            holder.add(Node("p", {}, Node("span", {"class": f"act {action}"}, f"Action: {ACTIONS[action]}")))
            for quoted in holder.walk():
                if quoted.tag == "blockquote":
                    quoted.attrs["class"] = "reply"
        node = Node("div", attrs, heading, basis, Node("div", {"class": "matter"}, *holder.children))
        if source.get("data-settled"):
            node.children.insert(1, Node("p", {"class": "settled"}, f"Settled: {source.get('data-settled')}"))
        self.item(section, words, node, made, source)
        return node

    def review_button(self, path: str) -> list[Node]:
        return [Node("a", {"class": "btn", "href": f"#{self.file_ids[path]}"}, "Review")] if path in self.file_ids else []

    def impact_table(self, table: Node) -> Node:
        heads = ["Changed", "Affects (direct / indirect)", "Risk", "Why it is risky", "What could go wrong", "Go to"]
        rows = [Node("tr", {}, *(Node("th", {}, head) for head in heads))]
        for head in rows[0].nodes()[3:5]:  # Judgment, whatever the row itself rests on.
            head.add(Node("br"), Node("span", {"class": "how guess"}, HOW["guess"]))
        for row in (one for one in table.walk() if one.tag == "tr" and one.nodes("td")):
            cells = row.nodes("td")
            title = squeeze(cells[0].text())
            self.where = f"Change impact, {title}"
            if len(cells) != 4:
                self.problem(f"a row has 4 cells (changed, affects, why, what could go wrong), not {len(cells)}")
                continue
            risk = self.risk(row)
            if not row.get("data-how"):
                self.problem("how sure is it? (data-how: said, seen or guess)")
            sure = self.how(row.get("data-how") or "guess", row)
            made = self.mark_of(row)
            places = places_of(row)
            for one in cells[1].walk():  # What stands further away is rarely in the same lines.
                if one.tag == "li" and not one.get("data-how") and squeeze(one.text()).startswith("Indirect"):
                    one.attrs["data-how"] = "guess"
            tree.change(row, self.dress)
            go = Node("span", {"class": "acts"})
            for number, place in enumerate(places):
                go.add(self.link(place, "Open file" if not number else place.path.rsplit("/", 1)[-1], "btn"))
            if places:
                go.add(*self.review_button(places[0].path))
            else:
                self.problem("no place in the code (data-at)")
            attrs = {name: row.get(name) for name in ("data-node", "data-label", "data-settled") if row.get(name)}
            line = Node(
                "tr",
                {**attrs, "data-risk": risk},
                cells[0],
                cells[1],
                Node("td", {}, chip(risk, RISKS[risk]), Node("br"), sure),
                cells[2],
                cells[3],
                Node("td", {}, go),
            )
            self.item("impact", title, line, made, row)
            rows.append(line)
        return Node("table", {}, *rows)

    def node_lines(self, source: Node) -> list[Node]:
        """Links for boxes of a diagram that have no row in the table."""
        lines = []
        for one in source.nodes("li"):
            self.where = f"Diagram, {squeeze(one.text())}"
            if not one.get("data-at"):
                self.problem("no place in the code (data-at)")
                continue
            place = places_of(one)[0]
            attrs = {name: one.get(name) for name in ("data-node", "data-label") if one.get(name)}
            acts = Node("span", {"class": "acts"}, self.link(place, "Open file", "btn"), *self.review_button(place.path))
            lines.append(Node("div", {"class": "jump", **attrs}, Node("b", {}, squeeze(one.text())), " ", acts))
        return lines

    def files(self, source: Node) -> list[Node]:
        parts: list[Node] = []
        named: set[str] = set()
        patterns = [row.get("data-file") for row in source.walk() if row.get("data-file")]
        owner = {}  # The most exact pattern that fits has a file. A file with a row of its own is in no pattern.
        for path in self.code.files:
            fitting = [path] if path in patterns else [one for one in patterns if one not in self.code.files and matches(one, path)]
            owner[path] = max(fitting, key=weight, default="")
        for table in source.nodes("table"):
            tier = table.get("data-tier")
            self.where = SECTIONS["files"]
            if tier not in TIERS:
                self.problem(f"data-tier is one of {', '.join(TIERS)}, not {tier!r}")
                continue
            title, heads = TIERS[tier]
            rows = [Node("tr", {}, *(Node("th", {}, head) for head in heads))]
            for row in (one for one in table.walk() if one.tag == "tr" and one.nodes("td")):
                pattern = row.get("data-file")
                self.where = f"{title}, {pattern or 'a row without a file'}"
                paths = [path for path, name in owner.items() if name == pattern and path not in named]
                if not paths:
                    self.problem("data-file names no file of this pull request")
                    continue
                named.update(paths)
                own = "".join(self.code.files[path]["own"] for path in paths)
                made = self.mark_of(row, own)
                tree.change(row, self.dress)
                if len(row.nodes("td")) != len(heads) - 1:
                    self.problem(f"a row has {len(heads) - 1} cells after the file, not {len(row.nodes('td'))}")
                first = Node("td", {}, *self.file_cell(pattern, paths))
                line = Node("tr", {"data-files": str(len(paths))}, first, *row.nodes("td"))
                self.item("files", pattern, line, made, row, self.file_ids.get(pattern) or file_ids([pattern])[pattern])
                rows.append(line)
            if len(rows) > 1:
                parts += [Node("h3", {}, title), Node("table", {"data-tier": tier}, *rows)]
        left = [path for path in self.code.files if path not in named]
        self.where = SECTIONS["files"]
        if left:
            more = f" and {len(left) - 8} more" if len(left) > 8 else ""
            self.problem(f"not listed: {', '.join(left[:8])}{more}")
        return parts

    def file_cell(self, pattern: str, paths: list[str]) -> list[tree.Child]:
        def size(path: str) -> Node:
            file = self.code.files[path]
            words = {"added": "new", "deleted": "deleted", "moved": f"moved from {file.get('was')}"}.get(file["state"], "")
            lines = lines_of(file["added"], file["removed"])
            return Node("div", {"class": "filesize"}, *lines, f" {words}" if words else "")

        if len(paths) == 1:
            file = self.code.files[paths[0]]
            return [self.link(Place(paths[0], old=file["state"] == "deleted"), paths[0]), size(paths[0])]
        inner = Node("ul", {"class": "pts"})
        for path in paths:
            gone = self.code.files[path]["state"] == "deleted"
            inner.add(Node("li", {}, self.link(Place(path, old=gone), path), size(path)))
        return [Node("details", {"class": "more"}, Node("summary", {}, f"{pattern} ({len(paths)} files)"), inner)]

    def section(self, name: str, source: Node | None) -> Node | None:
        title = SECTIONS.get(name) or (source.get("data-title") if source else "")
        self.where = title or name
        attrs = {"class": "sec", "id": name, "open": ""}
        around = self.around(source) if source else None
        made = self.mark_of(around) if around else ""
        inside: list[tree.Child] = []
        reason = source.get("data-none") if source else ""
        if source and not reason and not squeeze(source.text()):
            source = None
        if name == "suggestions" and not source:
            reason = reason or "Code review not requested."
        if name == "rcomments" and not source and not self.facts["comments"]:
            reason = reason or "No reviewer comments on this pull request."
        if not source and not reason:
            self.problem("this part is empty. Fill it, or give the reason in data-none")
            inside = [Node("p", {"class": "na"}, "This part is missing.")]
        elif reason:
            attrs["data-na"] = ""
            inside = [Node("p", {"class": "na"}, reason)]
        elif name == "files":
            inside = list(self.files(source))
        else:
            inside = self.free_section(name, source)
        if name == "tldr":
            inside = [Node("div", {"class": "card tldr"}, *inside), size_card(self.facts)]
        if name == "why":
            inside = [Node("div", {"class": "card why"}, *inside, self.ticket(source))]
        node = Node("details", attrs, Node("summary", {}, title), *inside)
        if source and around and (squeeze(around.text()) or reason):
            self.item(name, title, node, made, source, name)
        return node

    @staticmethod
    def around(source: Node) -> Node:
        """A section without the items in it. Shares its other nodes with the section."""
        items = ("article", "table") if source.get("id") in ("impact", "files") else ("article",)
        return Node(source.tag, source.attrs, *(c for c in source.children if isinstance(c, str) or c.tag not in items))

    def free_section(self, name: str, source: Node) -> list[tree.Child]:
        out: list[tree.Child] = []
        title = self.where
        for child in source.children:
            self.where = title
            if isinstance(child, Node) and child.tag == "article":
                out.append(self.article(name, child))
            elif isinstance(child, Node) and child.tag == "table" and name == "impact":
                out.append(self.impact_table(child))
            elif isinstance(child, Node) and child.get("data-nodes") == "" and "data-nodes" in child.attrs:
                out += self.node_lines(child)
            else:
                holder = Node("", {}, child)
                tree.change(holder, self.dress)
                out += holder.children
        self.where = title
        return out

    def ticket(self, source: Node | None) -> Node:
        tickets = self.facts["tickets"]
        read = source.get("data-ticket") if source else ""
        if not tickets:
            return Node("p", {"class": "note"}, "No ticket is linked.")
        if not read:
            self.problem(f"say in data-ticket whether {tickets[0]} was read, or why not")
        links: list[tree.Child] = ["Ticket: "]
        for at, one in enumerate(tickets):
            links += [", "] if at else []
            links.append(Node("a", {"href": one}, one) if one.startswith("http") else one)
        return Node("p", {"class": "note"}, *links, f". {read}" if read else "")

    def comments(self, source: Node | None) -> None:
        """Every open comment of a person has its item."""
        known = {one.get("data-comment") for one in source.walk()} if source else set()
        self.where = SECTIONS["rcomments"]
        threads = {one["id"]: one for one in self.facts["comments"]}
        for one in threads.values():
            covered = one["id"] in known or one["answers"] in known
            if not covered and not one["bot"] and not one["answers"] and one["who"] != self.facts["author"]:
                self.problem(f"the comment {one['id']} by {one['who']} has no item")

    def build(self, draft: str) -> Review:
        root, self.problems = tree.read(draft)
        self.parsed = list(root.walk())  # Kept, so that no later node gets the identity of one of these.
        self.origins = {id(node): at for at, node in enumerate(self.parsed)}
        self.where = ""
        self.reserved = {node.get("id") for node in self.parsed if node.get("id")}
        for node in self.parsed:
            if "data-at" in node.attrs and not self.names_a_place(node):
                self.problem(f"data-at={node.get('data-at')!r} names no place")
                del node.attrs["data-at"]
        main = root.first("main") or root
        self.look_over(main)
        self.file_ids = file_ids(self.code.files)
        parts = {node.get("id"): node for node in main.nodes("section")}
        for node in main.nodes():
            if node.tag != "section" or not node.get("id"):
                self.problem(f"<{node.tag}> stands outside the sections and is left out")
            elif node.get("id") not in WALKS and node.get("id") not in SECTIONS and not node.get("data-title"):
                self.problem(f"the section {node.get('id')!r} needs a data-title")
        walks = []
        for name in WALKS:
            self.where = WALKS[name]
            if name in parts and parts[name].nodes("section"):
                walks.append(self.walk(name, parts[name]))
            else:
                self.problem("no steps")
        out: list[tree.Child] = header(self.facts)
        if walks:
            out.append(Node("div", {"id": "human"}, *walks))
        extras = [name for name in parts if name not in WALKS and name not in SECTIONS]
        order = [name for name in SECTIONS if name != "notread"] + extras + ["notread"]
        self.comments(parts.get("rcomments"))
        for name in order:
            part = self.section(name, parts.get(name))
            if part:
                out += ["\n", part]
        page = Node("main", {}, *out)
        self.where = ""
        self.check_links(page)
        page.attrs = {
            "data-repo": self.facts["name"],
            "data-pr": str(self.facts["number"] or ""),
            "data-branch": self.facts["branch"],
            "data-base": self.facts["target"],
            "data-head": self.facts["head"],
            "data-guide": self.facts["guide"],
        }
        return Review(page, self.items, self.problems)

    @staticmethod
    def names_a_place(node: Node) -> bool:
        try:
            return bool(places_of(node))
        except NoCode:
            return False

    def changed_text(self) -> str:
        """The letters of every line that the pull request adds or removes."""
        if self.changed is None:
            try:
                patch = git(self.facts["folder"], "diff", "--no-color", "--no-ext-diff", "-U0", self.facts["start"], self.facts["head"])
            except NoCode:
                patch = ""
            self.changed = letters("\n".join(line[1:] for line in patch.split("\n") if line[:1] in ("+", "-")))
        return self.changed

    def look_over(self, main: Node) -> None:
        """What was left open in the draft, and quotes that are not in the pull request."""
        said = [self.facts["title"], self.facts["description"], *(one["body"] for one in self.facts["comments"])]
        said += [one["title"] for one in self.facts["commits"]]
        known = letters("\n".join(said))
        for section in main.nodes("section"):
            self.where = SECTIONS.get(section.get("id")) or WALKS.get(section.get("id")) or section.get("data-title")
            for node in section.walk():
                if squeeze(node.text()) == "…" and not node.nodes() or "…" in node.attrs.values():
                    self.problem(f"a <{node.tag}> still holds …")
                if node.attrs.pop("data-lost", ""):
                    about = node.get("data-at") or node.get("data-file")
                    self.problem(f"the code at {about} changed. Check what is said, then remove data-lost")
                if node.tag == "q" and letters(node.text()) not in known + self.changed_text():
                    self.problem(f"these words are not in the pull request: “{squeeze(node.text())[:80]}”")

    def check_links(self, page: Node) -> None:
        ids = {node.get("id") for node in page.walk()}
        for node in page.walk():
            href = node.get("href")
            if node.tag == "a" and href.startswith("#") and href[1:] not in ids:
                self.problem(f"the link “{squeeze(node.text())}” goes to {href}, which is not in the guide")


def letters(text: str) -> str:
    """The letters and digits of a text, to compare a quote without its spaces and marks."""
    return "".join(filter(str.isalnum, text)).lower()


def lines_of(added: int, removed: int) -> list[tree.Child]:
    return [Node("span", {"class": "add"}, f"+{added}"), " / ", Node("span", {"class": "del"}, f"-{removed}")]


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
    count = len(facts["commits"])
    bits.append(f" · {count} commit{'' if count == 1 else 's'}")
    when = f"{facts['read'][:10]}"
    covers = Node(
        "div",
        {"class": "meta covers"},
        "Covers commit ",
        Node("code", {"title": facts["head"]}, facts["head"][:10]),
        f". Last checked {when}.",
    )
    return [Node("h1", {}, facts["title"]), Node("div", {"class": "meta"}, *bits), covers]


def size_card(facts: dict) -> Node:
    size = facts["size"]
    source, tests = size["source"], size["tests"]
    other = [a + b for a, b in zip(size["other"], size["generated"])]
    total = [sum(row) for row in zip(source, tests, other)]
    lines = (total[1] + total[2]) or 1
    kinds = [("s-src", "Source", source), ("s-test", "Tests", tests), ("s-other", "Config, docs, generated", other)]
    share = [round(100 * (row[1] + row[2]) / lines, 1) for _name, _title, row in kinds]
    bar = Node("div", {"class": "bar", "title": "Share of added and removed lines"})
    table = Node("table", {}, Node("tr", {}, *(Node("th", {}, h) for h in ("Kind", "Files", "Added", "Removed", "Share"))))
    for (name, title, row), part in zip(kinds, share):
        pill = Node("i", {"class": "pill"}, *lines_of(row[1], row[2]))
        label = Node("span", {"class": "lbl"}, f"{title}: {row[0]} file{'' if row[0] == 1 else 's'}, ", pill)
        bar.add(Node("span", {"class": name, "style": f"width: {part}%"}, label))
        cells = [str(row[0]), f"+{row[1]}", f"-{row[2]}", f"{part}%"]
        kind = Node("td", {}, Node("span", {"class": f"dot {name}"}), title)
        table.add(Node("tr", {}, kind, *(Node("td", {"class": "num"}, cell) for cell in cells)))
    tested = [file["path"] for file in facts["files"] if file["kind"] == "tests"]
    how = Node("details", {"class": "src"}, Node("summary", {}, "How files were counted"))
    how.add(Node("p", {}, "By folder and file name, such as tests/ or .spec. Generated files are known by name or by a mark in them."))
    if tested:
        how.add(Node("p", {}, f"Counted as tests: {', '.join(tested[:40])}{' and more' if len(tested) > 40 else ''}"))
    without = [total[at] - tests[at] for at in range(3)]
    count = f" {total[0]} file{'' if total[0] == 1 else 's'}, "
    return Node(
        "div",
        {"class": "card size"},
        Node("div", {}, Node("b", {}, "Size:"), count, *lines_of(total[1], total[2]), " lines"),
        bar,
        table,
        Node("p", {"class": "without"}, Node("b", {}, "Without tests:"), f" {without[0]} files, ", *lines_of(*without[1:])),
        how,
    )
