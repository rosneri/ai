#!/usr/bin/env python3
"""Make the guide from a draft: add the code, links and sizes, check everything, write the page.

Usage:
  python3 finish.py --claims DRAFT         show each claim marked "seen" next to its lines
  python3 finish.py --claims --new DRAFT   only those that changed since they were last shown
  python3 finish.py DRAFT                  make the guide

DRAFT is the path that start.py printed. The guide is written even when a check fails, and
then it says that it is not complete and why. Correct the draft and run this again.

Exit code 1 means that something is not complete.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import tempfile
from pathlib import Path

import draft as drafts
import drawing
import first
import record
import tree
from content import SECTIONS, Builder, Code, Review, digest, places_of, squeeze
from opening import editor_here
from facts import FORMAT
from guides import read_whole, tool_version, write_whole
from page import place_libraries, template
from protect import hide_secrets
from refresh import restamp
from source import NoCode, clean, file_lines
from tree import Node
from versions import announce, first_copy, keep


def built(facts: dict, text: str) -> tuple[Review, Code]:
    code = Code(facts)
    builder = Builder(facts, code, facts["before"])
    review = builder.build(text)
    names = {item.id for item in review.items}
    for name, old in facts["before"].items():
        # The other parts can be told anew. An item that is not there any more must have been settled.
        if name not in names and old["section"] in ("matters", "risks") and name not in SECTIONS and not old["settled"]:
            review.problems.append(f"“{old['title']}” ({name}) was in the guide and is not in the draft. Keep it, with data-settled when it is done")
    return review, code


def with_ids(text: str, review: Review) -> str:
    """The draft with the address of every item in it, so that the next run keeps them."""
    root, _problems = tree.read(text)
    nodes = list(root.walk())
    for item in review.items:
        if item.section not in ("files", "tldr") and item.origin >= 0:
            nodes[item.origin].attrs["id"] = item.id
    return tree.write(root)


def since_card(facts: dict) -> Node | None:
    """The commits that came after the version before this one."""
    commits = facts["since"]
    if not commits:
        return None
    count = f"{len(commits)} commit{'' if len(commits) == 1 else 's'} since the version before"
    rows = [Node("li", {}, Node("code", {}, one["id"][:10]), f" {one['title']}") for one in commits]
    return Node("details", {"class": "more", "id": "since"}, Node("summary", {}, count), Node("ul", {"class": "pts"}, *rows))


def gaps_card(problems: list[str]) -> Node:
    rows = [Node("li", {}, one) for one in problems]
    title = Node("b", {}, "This guide is not complete.")
    return Node("div", {"class": "gaps", "id": "gaps"}, title, " What failed:", Node("ul", {"class": "pts"}, *rows))


def page_of(facts: dict, review: Review, remembered: str, problems: list[str], drawn: bool) -> str:
    main = Node("main", dict(review.main.attrs), *review.main.children)
    if not drawn:
        main.attrs["data-drawn"] = "unknown"  # The page checks its diagrams when it opens.
    extra = [card for card in (gaps_card(problems) if problems else None, since_card(facts)) if card]
    main.children[3:3] = extra  # After the title and the two lines under it.
    title = tree.write(Node("title", {}, f"Review guide: {facts['title']}"))
    made = restamp(f"{title}{tree.write(main)}{remembered}", template())
    if not made:
        raise SystemExit("The draft has no content yet.")
    return made[0]


def finish(facts: dict, text: str, same_age: bool = False) -> tuple[Path, list[str], str]:
    """Write the guide. Returns where it is, what is not complete, and what became of its diagrams.

    same_age keeps its place in the list, for a guide in which nothing is new.
    """
    text = hide_secrets(text)[0]
    review, code = built(facts, text)
    problems = list(dict.fromkeys(review.problems))
    path = Path(facts["path"])
    path.parent.mkdir(parents=True, exist_ok=True)
    history = facts["old"].get("history", [])
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    remembered = {
        "guide": facts["guide"],
        "run": facts["run"],
        "version": tool_version(),
        "head": facts["head"],
        "folder": facts["folder"],
        "editor": editor_here() or facts["old"].get("editor", ""),
        "about": drafts.about(facts),
        "commits": [{**one, "body": ""} for one in facts["commits"]],
        "comments": {one["id"]: one["when"] for one in facts["comments"]},
        "files": facts["files"],
        "size": first.counted(facts),
        "shape": facts["shape"],
        "proofs": facts.get("proofs", []),
        "parts": facts["parts"],
        "history": [*history, {"when": now, "head": facts["head"], "commits": len(facts["since"])}],
        "items": {
            item.id: {
                "section": item.section,
                "title": item.title,
                "risk": item.risk,
                "hash": item.hash,
                "news": item.news,
                "lines": item.lines,
                "settled": bool(item.settled),
            }
            for item in review.items
        },
        "code": code.kept,
        "draft": with_ids(text, review),
    }

    def write(drawn: bool) -> str:
        return page_of(facts, review, record.write({**remembered, "problems": problems}), problems, drawn)

    page = write(True)
    count = page.count('<pre class="mermaid')
    drawn = f"{count} diagrams, all drawn once as a test"
    if count:
        with tempfile.TemporaryDirectory(prefix="prg-") as folder:
            trial = Path(folder) / "guide.html"
            trial.write_text(page, encoding="utf-8")
            place_libraries(trial.parent)
            failed = drawing.failed(trial)
        if failed:
            problems += [f"a diagram cannot be drawn: {one}" for one in failed]
            drawn = f"{count} diagrams, {len(failed)} of them cannot be drawn"
        if failed is None:
            drawn = f"{count} diagrams, NOT TESTED: no browser on this computer can draw them. The page checks them when it opens"
        if failed or failed is None:
            page = write(failed is not None)

    if path.exists():
        before = read_whole(path)
        known = record.read(before)
        if known.get("run", "") not in (facts["run"], facts.get("run_before", "")):
            print("NOTE  Another run wrote this guide while you worked on the draft. That version is kept: see versions.py list.")
        if known.get("run") != facts["run"] and not only_the_day(before, page):
            announce(first_copy([path]))
            keep(path)
    write_whole(path, page, same_age)
    place_libraries(path.parent)
    return path, problems, drawn


def only_the_day(before: str, after: str) -> bool:
    """Whether the two pages differ only in when the pull request was last checked."""

    def bare(page: str) -> str:
        page = page.replace(record.block_in(page), "")
        return " ".join(re.sub(r"Last checked [\d-]+", "", page).split())

    return bare(before) == bare(after)


def report(path: Path, problems: list[str], drawn: str) -> None:
    if problems:
        print(f"\nNOT COMPLETE ({len(problems)}). The guide says so on its first page:")
        for one in problems:
            print(f"  - {one}")
    print(f"\n{drawn}")
    print(f"{'GUIDE' if problems else 'COMPLETE'}   {path}")


SHORT_WORDS = 300
# Words that make a claim larger than the lines it names. Most wrong claims had one of them.
LARGE = re.compile(
    r"\b(?:each|every|all|any|always|only|both|in any case|not|never|nothing|nobody|no longer|now|newly|becomes?|"
    r"removed|already|how many)\b",
    re.I,
)


def claims(facts: dict, text: str, lost: bool = True) -> list[str]:
    """Each claim that is seen in the code, and the lines that must show it. Without lost, only those with their old code."""
    root, _problems = tree.read(text)
    code = Code(facts)
    out = []
    for node in (one for one in root.walk() if one.get("data-how") == "seen"):
        if not lost and any(one.get("data-lost") for one in node.walk()):
            continue
        if node.tag == "article":
            title = node.first("h4") or node
            under = [one for one in node.walk() if one.tag == "li" and not one.get("data-how")]
            under = [one for one in under if not squeeze(one.text()).startswith("Alternative")]
        elif node.tag == "tr" and len(node.nodes("td")) > 1:
            title, cell = node.nodes("td")[:2]
            under = [one for one in cell.walk() if one.tag == "li"] or [cell]
            under = [one for one in under if not one.get("data-how") and not squeeze(one.text()).startswith("Indirect")]
        else:
            title, under = node, []
        said = [squeeze(title.text()), *(squeeze(one.text()) for one in under)]
        said = [said[0], *(f"- {one}" for one in said[1:] if not re.match(r"(And )?check\b", one, re.I))]
        rows = [f"   {one}" for one in said]
        large = dict.fromkeys(map(str.lower, LARGE.findall(" ".join(said))))
        if large:
            rows.append(f"   LOOK TWICE AT: {', '.join(large)}")
        for place in places_of(node):
            try:
                path = code.was(place.path) or place.path if place.old else place.path
                lines = file_lines(facts["folder"], code.commit(place), path)
            except NoCode as err:
                rows.append(f"     {err}")
                continue
            rows.append(f"     {'before the PR, ' if place.old else ''}{place}")
            last = place.last if place.first else min(len(lines), 40)
            for at in range(place.first or 1, min(last, len(lines)) + 1):
                line = clean(lines[at - 1])
                rows.append(f"     {at:>5}  {line[:400]}{' [… cut here, open the file]' if len(line) > 400 else ''}")
        out.append("\n".join(rows))
    return out


def shown_claims(facts: dict, text: str, memory: Path, only_new: bool) -> str:
    every = claims(facts, text)
    before = set(memory.read_text(encoding="utf-8").split()) if only_new and memory.is_file() else set()
    names = [digest(one) for one in every]
    memory.write_text("\n".join(names), encoding="utf-8")
    rows = [f"{number}. {one.strip()}" for number, (one, name) in enumerate(zip(every, names), 1) if name not in before]
    count = f"{len(rows)} of {len(every)} claims marked seen are shown." if every else "No claim is marked seen."
    return "\n\n".join([*rows, f"{count} Read the text without that mark in the draft itself."])


def not_shown(facts: dict, text: str, memory: Path) -> int:
    """How many claims nobody looked at next to their lines."""
    before = set(memory.read_text(encoding="utf-8").split()) if memory.is_file() else set()
    return sum(digest(one) not in before for one in claims(facts, text))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft", type=Path)
    ap.add_argument("--claims", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--new", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    try:
        facts = json.loads(args.draft.with_suffix(".json").read_text(encoding="utf-8"))
        text = args.draft.read_text(encoding="utf-8")
    except OSError as err:
        ap.error(f"{err.filename} is not there. Run start.py first")
    if facts.get("format") != FORMAT:
        print("This draft was started with another version of this tool. Run start.py again and copy the text into the new draft.")
        return 3
    if args.claims:
        print(shown_claims(facts, text, args.draft.with_suffix(".shown"), args.new))
        return 0
    path, problems, drawn = finish(facts, text)
    report(path, problems, drawn)
    unseen = not_shown(facts, text, args.draft.with_suffix(".shown"))
    if unseen:
        print(f"NOTE  {unseen} claims marked seen were not compared with their lines yet: finish.py --claims --new {args.draft}")
    words = len(squeeze(tree.read(text)[0].text()).split())
    if facts["shape"] == "short" and words > SHORT_WORDS:
        print(f"NOTE  This short guide has {words} words of yours, tables and details included. {SHORT_WORDS} are enough")
    args.draft.with_suffix(".done").write_text(digest(text), encoding="utf-8")  # The guide holds this text now.
    if problems:
        print(f"\nCorrect {args.draft} and run this again.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
