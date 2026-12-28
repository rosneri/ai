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
from typing import Callable, Iterable
from urllib.parse import quote

import first
import proofs
import tree
from first import lines_of, minutes, some
from shape import NEEDS
from source import NoCode, Place, excerpt, file_lines, git, mark, whole_change
from tree import Node

WALKS = {"lesson": "Lesson", "story": "Story", "technical": "Technical"}
# In the order on the page: what to judge first, the background after it.
SECTIONS = {
    "matters": "What matters",
    "files": "The files, in reading order",
    "impact": "Change impact and risk",
    "risks": "Risks and open questions",
    "overcomplication": "Overcomplication",
    "overengineering": "Overengineering",
    "rcomments": "Reviewer comments",
    "suggestions": "Suggestions",
    "missing": "What is missing",
    "why": "Why this task",
    "journey": "Journey",
    "arch": "Architecture",
    "data": "Data and domain model",
    "modules": "Modules involved",
    "api": "API and settings",
}
BACKGROUND = ("why", "journey", "arch", "data", "modules", "api")
FIRST = "First screen"
# What can be missing, in the order on the page.
GAPS = {
    "description": "Where the description and the code differ",
    "ticket": "Asked for and not done",
    "tests": "Tests that were removed, check less or will fail",
    "unread": "Not checked",
}
TIERS = {
    "close": ("Read closely, in this order", []),
    "skim": ("Skim", ["File", "What is in it"]),
    "skip": ("Safe to skip", ["File", "Why it is safe"]),
}
COMMA = re.compile(r",\s+|(?<=\d),(?=[^,\s]+:\d)")  # A file name can have one too.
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


GUESSED = re.compile(r"\b(?:probably|likely|perhaps|possibly|presumably|maybe|might|may|could|seems?|appears?)\b", re.I)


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
    risk: str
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


# A reason that says nothing about the file.
VAGUE = re.compile(
    r"(?:(?:it is |this is |a |only |just |very |low|no|small|simple|trivial|minor|safe|boring|boilerplate|wiring|plumbing|"
    r"config|settings|tests?|docs?|documentation|risk|changes?|updates?|code|and)[\s,.;-]*)+",
    re.I,
)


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
    return [Place.read(one, old) for one in COMMA.split(node.get("data-at")) if one.strip()]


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
        self.owner: dict[str, str] = {}  # the row or article of each file
        self.named: set[str] = set()
        self.closely = 0
        self.unread: list[str] = []  # files that Claude did not read
        self.untested: list[tuple[str, Node]] = []
        self.explained: dict[str, Node] = {}  # items by their address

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
        """Give a part its address, and say whether it is new."""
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
        risk = "" if origin.get("data-item") else node.get("data-risk")  # Told once, by the item itself.
        self.items.append(Item(name, section, title, source, risk, news, lines, settled, self.origins[id(origin)]))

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
        return Node("div", {"class": "snipwrap"}, Node("pre", attrs, code), self.link(place), *self.moved(code, place))

    def moved(self, code: Node, place: Place) -> list[Node]:
        """Which of these lines only came from another place. The page also shows it on the lines."""
        last = place.last or 10**9
        blocks = [one for one in self.facts.get("moves", []) if one["path"] == place.path and not place.old]
        blocks = [one for one in blocks if one["first"] <= last and one["last"] >= place.first]
        if not blocks:
            return []
        same = [one for one in blocks if not one.get("indented")]
        if same:
            code.attrs["data-moved"] = " ".join(f"{one['first']}-{one['last']}" for one in same)
        notes = []
        for these, words in ((same, "Moved, not changed: lines"), ([one for one in blocks if one.get("indented")], "Same text, indented differently, so look at what now decides whether it runs: lines")):
            said = "; ".join(f"{one['first']} to {one['last']} from {one['from']}:{one['line']}" for one in these)
            notes += [Node("p", {"class": "note"}, f"{words} {said}.")] if these else []
        return notes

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
        if section not in ("overcomplication", "overengineering", "rcomments", "suggestions"):
            self.tests(source, risk, basis, words)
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
        self.explained[node.get("id")] = node
        return node

    def tests(self, source: Node, risk: str, basis: Node, title: str) -> None:
        """Which test holds a risky behavior. The part about what is missing lists the ones without."""
        said = source.get("data-tests").strip()
        if not said:
            if risk in ("high", "medium") and not source.get("data-settled"):
                self.problem('which test covers it? (data-tests="path:12", or "none: where you looked", or "not needed: why")')
            return
        name, colon, reason = said.partition(":")
        if name.strip().lower() == "not needed" and reason.strip():
            basis.add(" ", Node("span", {"class": "tests"}, f"No test needed: {reason.strip()}"))
            return
        if name.strip().lower() == "none" and colon:
            basis.add(" ", Node("span", {"class": "tests none"}, f"No test found: {reason.strip() or 'nobody looked'}"))
            if not source.get("data-settled"):
                self.untested.append((title, source))
            return
        basis.add(" ", Node("span", {"class": "tests"}, "Tested in"))
        for one in COMMA.split(said):
            try:
                basis.add(" ", self.link(Place.read(one)))
            except NoCode as err:
                self.problem(f"data-tests: {err}")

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
            about = row.get("data-item")
            if len(cells) != (2 if about else 4):
                wanted = "2 cells (changed, affects)" if about else "4 cells (changed, affects, why, what could go wrong)"
                self.problem(f"a row has {wanted}, not {len(cells)}")
                continue
            if about:
                known = self.explained.get(about)
                if known is None:
                    self.problem(f"data-item names {about}, which is not an item of the guide")
                    continue
                row.attrs["data-risk"] = known.get("data-risk")
                link = Node("a", {"href": f"#{about}"}, "Why, and what could go wrong")
                cells += [Node("td", {"colspan": "2"}, link)]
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
            for place in places:
                name = f"{place.path.rsplit('/', 1)[-1]}{f':{place.first}' if place.first else ''}"
                go.add(self.link(place, name if len(places) > 1 else "Open file", "btn"))
            if places:
                go.add(*self.review_button(places[0].path))
            else:
                self.problem("no place in the code (data-at)")
            cells[0].add(Node("br"), sure)
            attrs = {name: row.get(name) for name in ("data-node", "data-label", "data-settled") if row.get(name)}
            line = Node(
                "tr",
                {**attrs, "data-risk": risk},
                cells[0],
                cells[1],
                Node("td", {}, chip(risk, RISKS[risk])),
                *cells[2:],
                Node("td", {}, go),
            )
            self.item("impact", title, line, made, row)
            self.explained.setdefault(line.get("id"), line)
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

    def owners(self, main: Node) -> None:
        """The most exact pattern that fits has a file. A file with a row of its own is in no pattern."""
        patterns = [row.get("data-file") for row in main.walk() if row.get("data-file") and row.tag in ("tr", "article")]
        for path in self.code.files:
            fitting = [path] if path in patterns else [one for one in patterns if one not in self.code.files and matches(one, path)]
            self.owner[path] = max(fitting, key=weight, default="")

    def left_out(self, source: Node | None, fits: Callable[[Node], bool]) -> None:
        """Says what stands where the page has no place for it. Nothing goes without a word."""
        for one in source.children if source else ():
            words = squeeze(one if isinstance(one, str) else one.text())
            if words and (isinstance(one, str) or not fits(one)):
                self.problem(f"“{words[:60]}” does not fit here and is left out")

    def files(self, source: Node) -> list[Node]:
        parts: list[Node] = []
        if source.get("id") == "files":
            self.left_out(source, lambda one: one.tag == "table" or bool(one.get("data-file")))
        closely = [one for one in source.nodes("article") if one.get("data-file")]
        if closely:
            parts.append(Node("h3", {}, TIERS["close"][0]))
            parts += filter(None, map(self.close_file, closely))
        for table in source.nodes("table"):
            tier = table.get("data-tier")
            self.where = SECTIONS["files"]
            if tier not in ("skim", "skip"):
                self.problem(f"data-tier is skim or skip, not {tier!r}. A file to read closely is an <article data-file>")
                continue
            title, heads = TIERS[tier]
            rows = [Node("tr", {}, *(Node("th", {}, head) for head in heads))]
            for row in (one for one in table.walk() if one.tag == "tr" and one.nodes("td")):
                pattern = row.get("data-file")
                self.where = f"{title}, {pattern or 'a row without a file'}"
                paths = self.paths_of(pattern)
                if not paths:
                    continue
                if "data-unread" in row.attrs:
                    self.unread += [path for path in paths if self.code.files[path]["kind"] != "generated"]
                reason = squeeze(" ".join(cell.text() for cell in row.nodes("td")))
                if VAGUE.fullmatch(reason):
                    self.problem(f"“{reason}” is not a reason that a reader can check. Say what the file holds")
                own = "".join(self.code.files[path]["own"] for path in paths)
                made = self.mark_of(row, own)
                tree.change(row, self.dress)
                if len(row.nodes("td")) != len(heads) - 1:
                    self.problem(f"a row has {len(heads) - 1} cells after the file, not {len(row.nodes('td'))}")
                cell = Node("td", {}, *self.file_cell(pattern, paths))
                if "data-unread" in row.attrs:
                    cell.add(Node("div", {"class": "note"}, "Not read by Claude"))
                line = Node("tr", {"data-files": str(len(paths))}, cell, *row.nodes("td"))
                self.item("files", pattern, line, made, row, self.file_ids.get(pattern) or file_ids([pattern])[pattern])
                rows.append(line)
            if len(rows) > 1:
                parts += [Node("h3", {}, title), Node("table", {"data-tier": tier}, *rows)]
        return parts

    def paths_of(self, pattern: str) -> list[str]:
        """The files of a row. Each file stands in one."""
        paths = [path for path, name in self.owner.items() if name and name == pattern and path not in self.named]
        if not paths:
            self.problem("data-file names no file of this pull request" if pattern not in self.named else "this file stands in two places")
        self.named.update(paths)
        return paths

    def all_named(self) -> None:
        left = [path for path in self.code.files if path not in self.named]
        self.where = SECTIONS["files"]
        if left:
            more = f" and {len(left) - 8} more" if len(left) > 8 else ""
            self.problem(f"not listed: {', '.join(left[:8])}{more}")

    def close_file(self, source: Node) -> Node | None:
        """A file to read closely: why, then each note above its lines, then the rest of the change."""
        path = source.get("data-file")
        self.where = f"Read closely, {path}"
        if not self.paths_of(path):
            return None
        file = self.code.files.get(path)
        if not file:
            self.problem("a pattern cannot be read closely. Name one file")
            return None
        made = self.mark_of(source, file["own"])
        self.closely += 1
        heading = Node("h4", {}, Node("span", {"class": "nth"}, str(self.closely)), " ", *self.file_cell(path, [path]))
        inside: list[tree.Child] = []
        shown = 0
        for child in source.children:
            if not isinstance(child, Node) or child.tag not in ("ul", "ol"):
                holder = Node("", {}, child)
                tree.change(holder, self.dress)
                inside += holder.children
                continue
            notes = Node("ol", {"class": "notes"})
            for note in child.nodes("li"):
                places = [] if note.get("data-how") else places_of(note)
                holder = Node("", {}, note)
                tree.change(holder, self.dress)
                self.forget_place(note)
                for place in places:
                    note.add(self.snippet(Node("pre", {"data-at": ("old:" if place.old else "") + str(place)})))
                shown += len(places)
                notes.add(note)
            inside.append(notes)
        if not squeeze(source.text()):
            self.problem("say why this file decides the pull request, and what to look at")
        node = Node("div", {"class": "card file", "data-path": path}, heading, *inside, *self.whole(file, shown))
        self.item("files", path, node, made, source, self.file_ids[path])
        return node

    def whole(self, file: dict, shown: int) -> list[Node]:
        """The whole change of a file. Open when nothing of it is shown yet and it is short."""
        path = file["path"]
        try:
            text, left = whole_change(self.facts["folder"], self.facts["start"], self.facts["head"], path, file.get("was", ""))
        except NoCode:
            text, left = "", 0
        if not text or file.get("binary"):
            return []
        code = Node("code", {"data-lang": "diff", "data-file": path}, text)
        wrap = Node("div", {"class": "snipwrap"}, Node("pre", {"class": "snip"}, code), *self.moved(code, Place(path)))
        if left:
            wrap.add(Node("p", {"class": "note"}, f"{some(left, 'more line')} of this change on GitHub or in your copy."))
        lines = file["added"] + file["removed"]
        attrs = {"class": "more whole"}
        if not shown and lines <= 60:
            attrs["open"] = ""
        return [Node("details", attrs, Node("summary", {}, f"The whole change: {some(lines, 'line')}"), wrap)]

    def file_cell(self, pattern: str, paths: list[str]) -> list[tree.Child]:
        def size(path: str) -> Node:
            file = self.code.files[path]
            words = {"added": "new", "deleted": "deleted", "moved": f"moved from {file.get('was')}"}.get(file["state"], "")
            lines = lines_of(file["added"], file["removed"])
            return Node("span", {"class": "filesize"}, *lines, f" {words}" if words else "")

        if len(paths) == 1:
            file = self.code.files[paths[0]]
            return [self.link(Place(paths[0], old=file["state"] == "deleted"), paths[0]), " ", size(paths[0])]
        inner = Node("ul", {"class": "pts"})
        for path in paths:
            gone = self.code.files[path]["state"] == "deleted"
            inner.add(Node("li", {}, self.link(Place(path, old=gone), path), " ", size(path)))
        return [Node("details", {"class": "more"}, Node("summary", {}, f"{pattern} ({len(paths)} files)"), inner)]

    def section(self, name: str, source: Node | None) -> Node | None:
        title = SECTIONS.get(name) or (source.get("data-title") or source.get("data-part") if source else "")
        self.where = title or name
        attrs = {"class": "sec", "id": name, "open": ""}
        around = self.around(source) if source else None
        made = self.mark_of(around) if around else ""
        inside: list[tree.Child] = []
        reason = source.get("data-none") if source else ""
        if source and not reason and name != "missing" and not squeeze(source.text()):
            source = None
        if name == "suggestions" and not source:
            reason = reason or "Code review not requested."
        if name == "rcomments" and not source and not self.facts["comments"]:
            reason = reason or "No reviewer comments on this pull request."
        if not source and not reason and name not in NEEDS[self.shape]:
            return None  # A guide of this shape has it only when Claude finds it worth telling.
        if not source and not reason:
            self.problem("this part is empty. Fill it, or give the reason in data-none")
            inside = [Node("p", {"class": "na"}, "This part is missing.")]
        elif reason:
            attrs["data-na"] = ""
            inside = [Node("p", {"class": "na"}, reason)]
        elif name == "files":
            inside = list(self.files(source))
        elif name == "missing":
            inside = self.missing(source)
        elif source.get("data-part"):
            inside = self.part(source)
            attrs["class"] += " part"
        else:
            inside = self.free_section(name, source)
        if name == "why":
            inside = [Node("div", {"class": "card why"}, *inside, self.ticket(source))]
        node = Node("details", attrs, Node("summary", {}, title), *inside)
        if name in BACKGROUND:
            attrs["data-background"] = ""
        if source and around and (squeeze(around.text()) or reason):
            self.item(name, title, node, made, source, name)
        return node

    @staticmethod
    def around(source: Node) -> Node:
        """A section without the items in it. Shares its other nodes with the section."""
        items = ("article", "table") if source.get("id") in ("impact", "files") or source.get("data-part") else ("article",)
        return Node(source.tag, source.attrs, *(c for c in source.children if isinstance(c, str) or c.tag not in items))

    def part(self, source: Node) -> list[tree.Child]:
        """One part of a large pull request: what matters in it, then its files."""
        paths = set()
        for row in source.walk():
            if row.get("data-file"):
                paths |= {path for path, name in self.owner.items() if name == row.get("data-file")}
        files = [self.code.files[path] for path in paths]
        size = Node("p", {"class": "partsize"}, f"{some(len(files), 'file')}, ")
        size.add(*lines_of(sum(file["added"] for file in files), sum(file["removed"] for file in files)), " lines")
        words = Node("", {}, *(c for c in source.children if isinstance(c, str) or c.tag not in ("article", "table")))
        tree.change(words, self.dress)
        articles = [self.article("matters", one) for one in source.nodes("article") if not one.get("data-file")]
        return [size, *words.children, *articles, *self.files(source)]

    def missing(self, source: Node | None) -> list[tree.Child]:
        """Where the pull request and what is said about it do not meet, and what nobody looked at."""
        lists: dict[str, Node] = {}
        for one in source.nodes("ul") if source else ():
            first_one = lists.setdefault(one.get("data-gap"), one)
            if first_one is not one:
                first_one.add(*one.children)
        self.left_out(source, lambda one: one.tag == "ul")
        for name in lists:
            if name not in GAPS:
                self.problem(f"data-gap is one of {', '.join(GAPS)}, not {name!r}")
        out: list[tree.Child] = []
        for name, title in GAPS.items():
            self.where = f"{SECTIONS['missing']}, {title}"
            given = lists.get(name)
            none = given.get("data-none") if given else ""
            if name == "ticket" and not self.facts["tickets"] and not (given and given.nodes("li")):
                none = "No ticket is linked."
            if name == "description" and not self.facts["description"] and not (given and given.nodes("li")):
                none = "The pull request has no description."
            if name == "tests" and none and self.facts.get("weaker"):
                self.problem(f"tests were removed or check less, so say what: {'; '.join(self.facts['weaker'][:6])}")
            if name == "tests" and not self.facts.get("weaker") and not (given and given.nodes("li")):
                none = none or "No test was removed, and none is switched off."
            out.append(Node("h3", {}, title))
            if none or not given or not given.nodes("li"):
                if not none:
                    self.problem("nothing is said. Fill it, or give the reason in data-none")
                out.append(Node("p", {"class": "na"}, none or "Nothing is said about this."))
                continue
            holder = Node("", {}, given)
            tree.change(holder, self.dress)
            out += holder.children
        untested = [(title, self.explained_at(origin)) for title, origin in self.untested]
        if untested:
            rows = [Node("li", {}, Node("a", {"href": f"#{at}"}, title)) for title, at in untested]
            out[4:4] = [Node("h3", {}, "Risky behavior without a test"), Node("ul", {"class": "pts"}, *rows)]
        self.where = SECTIONS["missing"]
        return out

    def explained_at(self, origin: Node) -> str:
        """The address of the item that was made from a part of the draft."""
        at = self.origins[id(origin)]
        return next((item.id for item in self.items if item.origin == at), "")

    def first_screen(self, source: Node | None, made: dict[str, Node], walks: list[Node]) -> Node:
        """What a reader has to know before anything else."""
        self.where = FIRST
        lines = source.nodes("p") if source else []
        what = next((one for one in lines if not {"data-item", "data-file"} & set(one.attrs)), None)
        risk = next((one for one in lines if "data-item" in one.attrs), None)
        begin = next((one for one in lines if "data-file" in one.attrs), None)
        self.left_out(source, lambda one: any(one is used for used in (what, risk, begin)))
        rows: list[tuple[str, list[tree.Child]]] = []
        if what is None or not squeeze(what.text()):
            self.problem("say in the first <p> what the pull request does")
        else:
            if len(what.text().split()) > 60:
                self.problem(f"what it does has {len(what.text().split())} words. Say it in 60 at most")
            tree.change(what, self.dress)
            rows.append(("What it does", what.children))
        rows.append(("Size", first.size(self.facts)))
        rows.append(("Main risk", self.main_risk(risk)))
        if begin is None or begin.get("data-file") not in self.code.files:
            self.problem("say where to start: <p data-file=\"path\"> with a file of this pull request")
        else:
            tree.change(begin, self.dress)
            path = begin.get("data-file")
            place = Node("a", {"href": f"#{self.file_ids[self.owner[path]] if self.owner[path] in self.file_ids else file_ids([self.owner[path]])[self.owner[path]]}"}, path)
            rows.append(("Start with", [place, ". ", *begin.children]))
        if self.facts.get("proofs"):
            rows.append(("Recorded proof", proofs.row(self.facts["proofs"], lambda path: self.code.address(Place(path)))))
        parts = [node for node in made.values() if "part" in node.classes()]
        if parts:
            links = Node("ol", {"class": "parts"})
            for node in parts:
                name = squeeze(node.nodes("summary")[0].text())
                links.add(Node("li", {}, Node("a", {"href": f"#{node.get('id')}"}, name), f", about {minutes(node)} min"))
            rows.append(("Parts", [links]))
        read = [node for name, node in made.items() if name not in BACKGROUND and "data-na" not in node.attrs]
        self.minutes = minutes(*read)
        time = f"About {some(self.minutes, 'minute')}"
        if walks:
            each = sorted({minutes(walk) for walk in walks})
            names = [WALKS[walk.get("id")] for walk in walks]
            many = len(names) > 1
            time += f" for Detailed. {' and '.join([', '.join(names[:-1]), names[-1]] if many else names)} take{'' if many else 's'} "
            time += f"{' to '.join(map(str, dict.fromkeys([each[0], each[-1]])))} minute{'' if each[-1] == 1 else 's'}{' each' if many else ''}"
        files = [file for file in self.code.files.values() if file["kind"] != "generated"]
        rows.append(("Reading time", [f"{time}. {self.closely} of {some(len(files), 'file')} need{'s' if self.closely == 1 else ''} close reading."]))
        if self.unread:
            read_by = f"{first.number(len(files) - len(self.unread))} of {some(len(files), 'file')}. What is said about the others rests on their names and sizes."
            rows.append(("Read by Claude", [read_by]))
        screen = first.screen(rows)
        if source:
            self.item("tldr", FIRST, screen, self.start_mark, source, "start")
        return screen

    def main_risk(self, said: Node | None) -> list[tree.Child]:
        """One sentence for the worst thing that can happen, as certain as the item that explains it."""
        order = list(RISKS)
        open_ones = [item for item in self.items if item.section in ("matters", "risks", "impact") and item.risk and not item.settled]
        worst = min((order.index(item.risk) for item in open_ones), default=len(order))
        if said is None or not squeeze(said.text()):
            self.problem('say the main risk: <p data-item="ADDRESS OF THE ITEM">')
            return ["Not said."]
        tree.change(said, self.dress)
        about = said.get("data-item")
        if about == "none":
            if worst <= order.index("medium"):
                self.problem("an item has a risk of medium or higher, so the main risk is not none")
            return [chip("low", RISKS["low"]), " ", *said.children]
        node = self.explained.get(about)
        if node is None:
            self.problem(f"the main risk names {about or 'no item'}, which is not an item of the guide (data-item)")
            return list(said.children)
        level = node.get("data-risk")
        if order.index(level) > worst:
            self.problem(f"the main risk is {level}, and an item has a higher risk")
        row = node.tag == "tr"
        marks = [one for one in (node.nodes("td")[0] if row else node).walk() if "how" in one.classes()]
        sure = copy.deepcopy(marks[-1 if row else 0]) if marks else None  # The row's own mark is the last in its first cell.
        if said.get("data-how") not in ("", *HOW):
            self.problem(f"data-how is one of {', '.join(HOW)}, not {said.get('data-how')!r}")
        # The sentence can say more than the lines show. Its own words tell.
        if sure and "seen" in sure.classes() and (said.get("data-how") == "guess" or GUESSED.search(said.text())):
            sure = self.how("guess", said)
        out = [chip(level, RISKS[level]), " ", *said.children, " ", Node("a", {"href": f"#{about}"}, "Why")]
        return [*out, " ", sure] if sure else out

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

    def repeats(self, walks: list[Node]) -> None:
        """A step that only tells another one again is not worth the reader's time."""
        seen: list[tuple[str, str, set[str]]] = []
        for walk in walks:
            for step in walk.nodes("section"):
                title = squeeze(step.first("h2").text())
                name = f"{WALKS[walk.get('id')]}, {title}"
                self.where = name
                drawing = "".join(one.text() for one in step.walk() if one.tag == "pre")
                words = set(re.findall(r"[a-z]{4,}", " ".join(one.text() for one in step.walk() if one.tag == "li").lower()))
                for other, same, others in seen:
                    alike = len(words & others) / (len(words | others) or 1)
                    if drawing and drawing == same:
                        self.problem(f"shows the same picture as “{other}”. Draw what is new here, or drop the step")
                    elif min(len(words), len(others)) > 8 and alike > 0.6:
                        self.problem(f"says the same as “{other}”. Keep one of them")
                seen.append((name, drawing, words))

    def comments(self, source: Node | None) -> None:
        """Every open comment of a person has its item."""
        if source and source.get("data-none"):
            return  # Claude says why none of them needs an answer.
        known = {one.get("data-comment") for one in source.walk() if one.get("data-comment")} if source else set()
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
        self.shape = self.facts.get("shape", "full")
        first_lines = next((node for node in main.nodes("section") if node.get("id") == "tldr"), None)
        self.start_mark = self.mark_of(first_lines) if first_lines else ""
        self.look_over(main)
        self.file_ids = file_ids(self.code.files)
        self.owners(main)
        parts = {node.get("id"): node for node in main.nodes("section")}
        for node in main.nodes():
            if node.tag != "section" or not node.get("id"):
                self.problem(f"<{node.tag}> stands outside the sections and is left out")
            elif node.get("id") not in {**WALKS, **SECTIONS, "tldr": ""} and not node.get("data-title") and not node.get("data-part"):
                self.problem(f"the section {node.get('id')!r} needs a data-title")
        walks = []
        for name in WALKS:
            self.where = WALKS[name]
            if name in parts and parts[name].nodes("section"):
                walks.append(self.walk(name, parts[name]))
            elif name in NEEDS[self.shape]:
                self.problem("no steps")
        self.repeats(walks)
        self.where = ""
        divided = [name for name, node in parts.items() if node.get("data-part")]
        if self.facts.get("parts") and not divided:
            self.problem('this pull request is large now. Divide "matters" and "files" into parts: <section id="part-1" data-part="TITLE">')
        extras = [name for name in parts if name not in WALKS and name not in SECTIONS and name not in divided and name != "tldr"]
        order = [name for name in SECTIONS if name not in BACKGROUND]
        order[:1] = [*divided, "matters"]
        order += [name for name in SECTIONS if name in BACKGROUND] + extras
        self.comments(parts.get("rcomments"))
        made: dict[str, Node] = {}
        # The items first, because the table and the list of what is missing point at them.
        for name in sorted(order, key=lambda name: name == "missing" or (name == "impact") * 0.5):
            if divided and name in ("matters", "files") and name not in parts:
                continue
            part = self.section(name, parts.get(name))
            if part:
                made[name] = part
        self.all_named()
        for at, name in enumerate(divided, 1):
            made[name].nodes("summary")[0].children.insert(0, f"Part {at} of {len(divided)}: ")
        made = {name: made[name] for name in order if name in made}
        screen = self.first_screen(parts.get("tldr"), made, walks)
        out: list[tree.Child] = [*first.header(self.facts), screen]
        if walks:
            out.append(Node("div", {"id": "human"}, *walks))
        for part in made.values():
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
            "data-shape": self.shape,
            "data-minutes": str(self.minutes),
        }
        for walk in walks:
            walk.attrs["data-minutes"] = str(minutes(walk))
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
        said += [f"{one['title']}\n{one['body']}" for one in self.facts["commits"]]
        known = letters("\n".join(said))
        for section in main.nodes("section"):
            self.where = {**SECTIONS, "tldr": FIRST}.get(section.get("id")) or WALKS.get(section.get("id")) or section.get("data-title")
            for node in section.walk():
                last = node.children[-1] if node.children and isinstance(node.children[-1], str) else ""
                if re.search(r"(?:^|\s)…$", squeeze(last)) or any(re.search(r"(?:^|[\s-])…$", value) for value in node.attrs.values()):
                    self.problem(f"a <{node.tag}> still holds …")
                if node.attrs.pop("data-lost", ""):
                    about = node.get("data-at") or node.get("data-file")
                    self.problem(f"the code at {about} changed. Check what is said, then remove data-lost")
                if node.tag == "li" and node.get("data-at") and not node.get("data-how") and section.get("id") != "files" and not self.in_file(node, section):
                    self.problem(f"“{squeeze(node.text())[:60]}” names a place, so say how you know it (data-how)")
                if node.tag == "q" and letters(node.text()) not in known + self.changed_text():
                    self.problem(f"these words are not in the pull request: “{squeeze(node.text())[:80]}”")

    @staticmethod
    def in_file(node: Node, section: Node) -> bool:
        """Whether it is a note about the lines of a file, or a box of a diagram. Those need no mark."""
        around = [one for one in section.walk() if one.get("data-file") or "data-nodes" in one.attrs]
        return any(node is inside for one in around for inside in one.walk())

    def check_links(self, page: Node) -> None:
        ids = {node.get("id") for node in page.walk()}
        for node in page.walk():
            href = node.get("href")
            if node.tag == "a" and href.startswith("#") and href[1:] not in ids:
                self.problem(f"the link “{squeeze(node.text())}” goes to {href}, which is not in the guide")


def letters(text: str) -> str:
    """The letters and digits of a text, to compare a quote without its spaces and marks."""
    return "".join(filter(str.isalnum, text)).lower()
