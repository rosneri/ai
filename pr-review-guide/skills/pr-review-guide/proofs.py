"""Recorded proofs of a pull request (https://github.com/rosneri/proof-recipe): find them, and link to them.

A proof can be behind a link in the description or a comment, in the pull request itself, or only in
the user's copy of the code. This only reads. It never opens or runs a player.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Callable
from urllib.parse import quote, unquote, urlparse

from source import NoCode, git
from tree import Child, Node

# Anybody can write the text, so no pattern looks further than a real link needs.
LINK = re.compile(
    r"!?\[(?P<words>(?:[^\[\]\n]|\[[^\[\]\n]{0,200}\]){0,300})\]\(\s{0,5}<?(?P<address>https?://[^\s<>()\[\]]{1,2000})>?[^()\n]{0,200}\)"
    r"|<a\b[^<>]{0,300}?\bhref=[\"'](?P<link>https?://[^\"'<>\s]{1,2000})[\"'][^<>]{0,300}>(?P<name>[^\n]{0,300}?)</a>"
    r"|(?P<bare>https?://[^\s<>\"')\]]{1,2000})",
    re.I,
)
NAMED = re.compile(r"\[([^\[\]\n]{1,200})\]\[([^\[\]\n]{0,100})\]")  # [words][name], with the address on a line of its own
ADDRESS = re.compile(r"^ {0,3}\[([^\[\]\n]{1,100})\]:[ \t]{0,20}(https?://[^\s<>]{1,2000})[^\n]{0,300}$", re.M)
MUCH = 20_000  # characters of one text
WORD = re.compile(r"(?<![\w-])(?<!living )(?<!burden of )proofs?(?![\w-]| of (?:concept|work|stake))|(?<![\w-])proof-(?:run|player|video|recording)s?(?![\w-])", re.I)
# "Recorded proof: " and a line that starts with **Proof** say what the link after them is.
LABEL = re.compile(r"[:|][\s*_|]{0,20}$|^[\s>*_-]{0,20}(?:recorded )?proofs?[\s*_\u2013\u2014-]{1,10}$", re.I)
SUMMARY = re.compile(r"# Proof run\b.*?^Proved (\d+) of (\d+) flows? against(?:[^\n]*\bcommit (\w{7,40})\b)?", re.S | re.M)
PLACES = ("out/*", "*/out/*", "*/*/out/*")
MOST = 3  # Of each kind, so that links in the text never push out the user's own proof.


def is_address(text: str) -> bool:
    """Whether a link leads anywhere. An example such as http://[HOST]:8080 does not."""
    try:
        return bool(urlparse(text).hostname)
    except ValueError:
        return False


def names_proof(words: str, address: str) -> bool:
    """Whether a link is about a recorded proof. A repository or a folder with that name is not enough."""
    if WORD.search(words):
        return True
    parsed = urlparse(address)
    path = unquote(parsed.path)
    if (parsed.hostname or "").endswith("github.com"):
        path = re.sub(r"^/[^/]+/[^/]+", "", path)
    return WORD.search(re.sub(r"[/_.]+", " ", path)) is not None


def linked(text: str, where: str) -> list[dict]:
    """The links to proofs in a text of the pull request."""
    text = re.sub(r"<!--.*?(?:-->|$)", "", "".join(text[:MUCH].split("```")[::2]), flags=re.S)
    places = {name.lower(): address for name, address in ADDRESS.findall(text)}
    text = NAMED.sub(lambda one: f"[{one[1]}]({places.get((one[2] or one[1]).lower(), '')})", ADDRESS.sub("", text))
    found = []
    title = ""
    for line in text.splitlines():
        if re.match(r" {0,3}#{1,6} ", line) or re.fullmatch(r"\s*\*\*[^*]+\*\*:?\s*", line) or line.rstrip().endswith(":"):
            title = line[:300]
        end = 0
        alone = not re.search(r"\w", re.sub(r"^\s*\d{1,3}[.)]", "", LINK.sub("", line)))
        for match in LINK.finditer(line):
            before, end = line[end : match.start()], match.end()
            address = match["address"] or match["link"] or match["bare"].rstrip(".,;:")
            words = html.unescape(match["words"] or match["name"] or "")
            if match["bare"] or LABEL.search(before):
                words = f"{before} {words}"
            found.append((f"{title} {words}" if alone else words, address))
    return [{"kind": "link", "url": address, "where": where} for words, address in found if is_address(address) and names_proof(re.sub(r"<[^<>]{1,300}>", "", words), address)]


def said_in(summary: str) -> str:
    match = SUMMARY.match(summary)
    if not match:
        return ""
    return f"{match[1]} of {match[2]} flows proved" + (f" at commit {match[3][:7]}" if match[3] else "")


def committed(facts: dict) -> list[dict]:
    """Proofs that are files of the pull request."""
    found = []
    for file in facts["files"]:
        if file["path"].rpartition("/")[2] != "summary.md" or file["state"] == "deleted":
            continue
        try:
            said = said_in(git(facts["folder"], "cat-file", "blob", f"{facts['head']}:{file['path']}"))
        except NoCode:
            continue
        if said:
            found.append({"kind": "file", "path": file["path"], "said": said})
    return found


def on_disk(facts: dict) -> list[dict]:
    """Proofs in the user's copy that were recorded at a commit of this pull request. The newest first."""
    folder = Path(facts["folder"])
    commits = {facts["head"], *(one["id"] for one in facts["commits"])}
    found = []
    for pattern in PLACES:
        for file in folder.glob(f"{pattern}/run.json"):
            try:
                run = json.loads(file.read_text(encoding="utf-8"))
                commit, flows = str(run["commit"]), run["flows"]
                proved = sum(flow["verdict"] == "proved" for flow in flows)
                when = str(run["startedAt"])
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if git(facts["folder"], "ls-files", "--", str(file)):
                continue  # A file of the repository is what its author says, not a run on this computer.
            if len(commit) >= 7 and any(one.startswith(commit) for one in commits):
                path = file.parent.relative_to(folder).as_posix()
                found.append({"kind": "disk", "path": path, "said": f"{proved} of {len(flows)} flows proved", "commit": commit[:7], "when": when})
    return sorted(found, key=lambda one: one["when"], reverse=True)


def proofs_of(facts: dict) -> list[dict]:
    """Every proof that is about this pull request, each once."""
    found = linked(facts["description"], "the description")
    for comment in facts["comments"]:
        found += linked(comment["body"], f"a comment by {comment['who']}")
    once = {one["url"]: one for one in reversed(found)}
    return [*list(reversed(list(once.values())))[:MOST], *committed(facts)[:MOST], *on_disk(facts)[:MOST]]


def shown(one: dict, address: Callable[[str], str]) -> list[Child]:
    """A proof on the first screen. `address` says where a file is on GitHub."""
    if one["kind"] == "link":
        host = urlparse(one["url"]).hostname or ""
        return [Node("a", {"href": quote(one["url"], safe=":/?#[]@!$&'()*+,;=%~"), "target": "_blank", "rel": "noopener"}, f"Open it on {host}"), f", linked in {one['where']}."]
    if one["kind"] == "file":
        name = Node("a", {"href": address(one["path"]), "target": "_blank", "rel": "noopener"}, one["path"]) if address(one["path"]) else Node("code", {}, one["path"])
        return ["In this pull request: ", name, f", {one['said']}."]
    link = Node("a", {"class": "file", "data-proof": one["path"]}, one["path"])
    return ["Only on your computer: ", link, f", {one['said']} at commit ", Node("code", {}, one["commit"]), "."]


def row(proofs: list[dict], address: Callable[[dict], str]) -> list[Node]:
    """The row of the first screen."""
    return [Node("div", {"data-proof": "disk"} if one["kind"] == "disk" else {}, *shown(one, address)) for one in proofs]
