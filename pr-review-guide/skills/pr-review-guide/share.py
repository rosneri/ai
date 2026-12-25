#!/usr/bin/env python3
"""Make a copy of a guide that can be sent: one file that opens on any computer, without internet.

Usage:
  python3 share.py GUIDE [--to FILE] [--yes]

The copy holds the review with its code and diagrams. It leaves out the reader's questions, notes
and marks, what only the tool needs, and the paths on this computer. Links go to GitHub.

First it looks whether everybody may see the pull request. When it is private, or when that cannot
be told, nothing is written, and the exit code is 2. With --yes the copy is made anyway.
FILE is a file or a folder. Without it, the copy goes to the folder to-send next to the guide.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Callable
from urllib.parse import quote, unquote

import record
import tree
from editor import LINK, clone_of
from facts import NoFacts, github
from guides import looks_like_guide, read_whole, review_in, usual_places, write_whole
from identity import Identity, identity_of
from page import VENDOR, build, template
from protect import hide_secrets, protect
from refresh import extract_title, upgrade_main
from tree import Node

OUTSIDE = re.compile(r"https?://(?!(?:127\.0\.0\.1|localhost|\[::1\])(?:[:/]|$))", re.I)
NEWS = ("data-news", "data-fresh", "data-editor", "data-proof")
GONE = "a folder on another computer"
END = r"[^\s<>\"'`)\],;|{}]*"
FRONT = r"(?:[a-z][a-z-]*://(?:file)?)?(?:(?<![\w.])|(?<=://file)|(?<=\s-[A-Z]))"  # Also behind cursor://file and -I.
EDITOR = r"(?:cursor|windsurf|vscode|vscode-insiders|idea|zed|subl|txmt)://file/"


class NoCopy(Exception):
    """The message says why there is no copy."""


def who_sees(about: Identity) -> str:
    """Why this code could be a secret. Empty when everybody can see the pull request."""
    if not about.repo or about.repo.startswith("local/"):
        return "This guide is about code that is not on GitHub, so nobody else may know it."
    try:
        found = github(f"repos/{about.repo}")
        if not isinstance(found, dict) or "private" not in found:
            raise NoFacts("GitHub gave no clear answer")
        if found["private"] or found.get("visibility", "public") != "public":
            return f"{about.repo} is private. Whoever gets the copy can read its code."
        if not about.pull:
            github(f"repos/{about.repo}/commits/{about.head}")  # A branch can be on this computer only.
    except NoFacts as err:
        return f"It is not known whether everybody can see this code in {about.repo}: {err}."
    return ""


def is_code(node: Node) -> bool:
    """Whether a part shows lines of the pull request. They stay as they are, whatever they say."""
    return node.tag == "pre" and "mermaid" not in node.classes() and any(one.get("data-file") for one in node.walk())


def places_here(page: str, main: Node, guide: Path) -> tuple[list[Path], list[Path]]:
    """The folders that the page may name: copies of the code, and others on this computer."""
    kept = record.read(page)
    found = [Path(kept["folder"])] if kept.get("folder") else []
    for node in main.walk():
        link = LINK.match(node.get("data-editor") or node.get("href"))
        if not link:
            continue
        path, inside = unquote(link.group(2)), node.get("data-at").split(":")[0]
        clone = Path(path[: -len(inside)]) if inside and path.endswith(f"/{inside}") else clone_of(Path(path))
        found += [clone] if clone else []
    return list(dict.fromkeys(found)), [guide.resolve().parent, guide.absolute().parent]


def cleaner(clones: list[Path], others: list[Path]) -> Callable[..., str]:
    """A function that takes the folders of this computer out of a text."""
    homes = [str(one) for one in dict.fromkeys((Path.home(), Path.home().resolve()))]

    def forms(folders: list[Path]) -> str:
        # A folder such as /app or /tmp says nothing about anybody, and it can be an address in the text.
        names = {str(one) for one in folders if len(one.parts) > 2}
        names |= {f"~{str(one)[len(home):]}" for one in folders for home in homes if str(one).startswith(f"{home}/")}
        return "|".join(re.escape(one) for one in sorted(names, key=len, reverse=True)) or "(?!)"

    inside = forms(clones)
    usual = [Path(one.split("*")[0]).expanduser() for one in usual_places() if one.startswith("~/")]
    known = forms([*others, *map(Path, homes), *(one for one in usual if one != Path.home())])
    rest = re.compile(rf"{FRONT}(?:{known})(?![\w-]){END}")
    quoted = re.compile(rf"([\"'`]){FRONT}(?:{known})/[^\"'`\n]*(?=\1)")  # In quotes, a name can have spaces.
    # The name of the home folder, also in forms that no rule above knows.
    deep = [one for one in homes if one.count("/") > 1]
    name = [rf"(?<![\w.]){re.escape(form)}" for one in deep for form in (one, quote(one))]
    name += [re.escape(form) for one in deep for form in (one.replace("/", "-"), quote(one, safe=""))]

    command = re.compile(rf"{FRONT}(?:{known})/[^\n&|;<>]*")  # In code, no words follow a path.

    def clean(text: str, code: bool = False) -> str:
        text = re.sub(rf"{FRONT}(?:{inside})/(?=[\w.])", "", text)
        text = re.sub(rf"{FRONT}(?:{inside})(?![\w-])/?", GONE, text)
        text = command.sub(GONE, text) if code else quoted.sub(rf"\1{GONE}", text)
        text = re.sub(EDITOR + END, GONE, rest.sub(GONE, text))
        for one in name:
            text = re.sub(one + r"(?![A-Za-z0-9])" + END, GONE, text)
        return text

    return clean


def without_this_computer(main: Node, clean: Callable[..., str]) -> None:
    """Take out the paths, the links that work only here, and what is new since an earlier version."""
    code = {id(one) for node in main.walk() if is_code(node) for one in node.walk()}

    def words(node: Node, text: str) -> str:
        if "mermaid" in node.classes():  # A line that opens a file here has no other use.
            text = "".join(line for line in text.splitlines(keepends=True) if not line.lstrip().startswith("click ") or clean(line) == line)
        if "meta" in node.classes():
            text = re.sub(r"·\s*links open in [^·]*", "", text)
        return clean(text, node.tag in ("code", "pre") and "mermaid" not in node.classes())

    def one(node: Node) -> tree.Child | list[tree.Child]:
        if node.get("id") == "since" or "data-proof" in node.attrs or node.text().startswith("Open the workspace first"):
            return []
        for name in NEWS:
            node.attrs.pop(name, None)
        address = node.get("href")
        if address and not address.startswith("#") and (not OUTSIDE.match(address) or clean(address) != address):
            for name in ("href", "target", "rel"):
                node.attrs.pop(name, None)
            node.tag = "span"
        node.attrs = {name: value if name == "href" else clean(value) for name, value in node.attrs.items()}
        if id(node) not in code:
            node.children = [words(node, child) if isinstance(child, str) else child for child in node.children]
        return node

    tree.change(main, one)
    for points in (node for node in main.walk() if node.tag == "dl" and "points" in node.classes()):
        kept: list[Node] = []
        for row in points.nodes():
            if row.tag != "dd" or row.children:
                kept.append(row)
            elif kept and kept[-1].tag == "dt":
                kept.pop()  # The name of a row that says nothing now.
        points.children = list(kept)


def in_page(name: str) -> tuple[str, str]:
    """A library as data in the page, and what lets it run when the page asks for it."""
    text = (VENDOR / name).read_text(encoding="utf-8")
    kept = json.dumps(text, ensure_ascii=False).replace("<", "\\u003c")
    mark = base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()
    return f'<script type="application/json" data-library="{name}">{kept}</script>\n', f"'sha256-{mark}'"


def copy_of(page: str, guide: Path, linked: str = "") -> str:
    """The guide as one file. With linked, the libraries stay in that folder and are not put in."""
    review = review_in(page)
    if not looks_like_guide(page) or "<details" not in review:
        raise NoCopy("this is not a review guide")
    safe = upgrade_main(protect(review)[0], identity_of(page))
    root, _problems = tree.read(safe)
    main = root.first("main")
    if main is None:
        raise NoCopy("this is not a review guide")
    code = [node.text() for node in main.walk() if is_code(node)]
    clean = cleaner(*places_here(page, main, guide))
    without_this_computer(main, clean)
    if [node.text() for node in main.walk() if is_code(node)] != code:
        raise NoCopy("the copy would change code in the review")
    main.attrs["data-copy"] = "yes"
    review = tree.write(main)
    title = clean(hide_secrets(extract_title(page) or "")[0])
    names = [file.name for file in sorted(VENDOR.glob("*.js")) if "mermaid" not in file.name or 'class="mermaid' in review]
    libraries, marks = zip(*map(in_page, names)) if not linked else ((), ())
    return build(review, title, template(), linked, more="".join(libraries), marks=" ".join(marks))


def name_for(about: Identity, guide: Path) -> str:
    name = re.sub(r"[^A-Za-z0-9._]+", "-", f"{about.repo.split('/')[-1]}-{about.pull or about.branch}").strip("-.")
    if not about.key:
        name = re.sub(r"[^A-Za-z0-9._]+", "-", guide.stem).strip("-.")
    return f"review-guide-{name or 'copy'}.html"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("guide", type=Path)
    ap.add_argument("--to", type=Path, help="a file or a folder")
    ap.add_argument("--yes", action="store_true", help="the user agreed to a copy of code that is not public")
    ap.add_argument("--linked", default="", help=argparse.SUPPRESS)
    args = ap.parse_args()
    guide = args.guide.expanduser()
    try:
        page = read_whole(guide)
        about = identity_of(page)
        made = copy_of(page, guide, args.linked)
    except (OSError, NoCopy) as err:
        print(f"No copy was made of {guide}: {err}", file=sys.stderr)
        return 1
    warning = who_sees(about)
    if warning and not args.yes:
        print(f"NOT MADE. {warning}\nAsk the user. When they agree, run this again with --yes.")
        return 2
    target = (args.to or guide.resolve().parent / "to-send").expanduser()
    if target.is_dir() or not target.suffix:
        target = target / name_for(about, guide)
    if target.resolve() == guide.resolve():
        print("The copy cannot replace the guide itself. Name another file.", file=sys.stderr)
        return 1
    target.parent.mkdir(parents=True, exist_ok=True)
    write_whole(target, made)
    if warning:
        print(f"CAREFUL  {warning}")
    print(f"COPY     {target}  ({max(1, round(len(made.encode()) / 1_000_000))} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
