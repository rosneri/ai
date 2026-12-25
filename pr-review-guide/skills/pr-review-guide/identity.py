"""Which pull request a guide is about: repository, number or branch, and commit."""
from __future__ import annotations

import hashlib
import html
import re
from dataclasses import dataclass

from guides import review_in

NAME = r"[A-Za-z0-9][A-Za-z0-9_-]*/[A-Za-z0-9._-]+"
PULL_LINK = re.compile(rf'href="https://github\.com/({NAME})/pull/(\d+)[^"]*"')
PULL_TEXT = re.compile(rf"^({NAME})\s*(?:PR\s*#?|#)\s*(\d+)\b")
HEADER = re.compile(r'<div class="meta">(.*?)</div>', re.S)
SHA = re.compile(r"reviewed at\s+(?:<[^>]+>\s*)*([0-9a-f]{7,64})\b")


@dataclass(frozen=True)
class Identity:
    repo: str = ""  # owner/name
    pull: int = 0
    branch: str = ""  # only when there is no pull request
    head: str = ""
    base: str = ""

    @property
    def key(self) -> str:
        """The same text for two guides about the same work. Empty when that is not certain."""
        if self.repo and self.pull:
            return f"{self.repo.lower()}#{self.pull}"
        if self.repo and self.branch:
            return f"{self.repo.lower()}@{self.branch}"
        return ""


    @property
    def name(self) -> str:
        """The key as a file name. Two keys never share one."""
        name = re.sub(r"[^a-z0-9._]+", "-", self.key.lower()).strip("-.")[:120]
        plain = self.repo.count("-") == 0 and self.pull
        return name if plain or not name else f"{name}-{hashlib.sha256(self.key.encode()).hexdigest()[:6]}"


def plain(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def identity_of(page: str) -> Identity:
    """From the guide's own record, or from the header of a guide written before 0.3.0."""
    page = review_in(page) or page
    tag = re.match(r"<main\b[^>]*>", page)
    if tag and "data-repo=" in tag.group(0):
        record = {name: html.unescape(value) for name, value in re.findall(r'data-([a-z]+)="([^"]*)"', tag.group(0))}
        if re.fullmatch(NAME, record.get("repo", "")):
            number = record.get("pr", "")
            return Identity(
                record["repo"],
                int(number) if number.isdigit() else 0,
                "" if number.isdigit() else record.get("branch", ""),
                record.get("head", ""),
                record.get("base", ""),
            )
    header = HEADER.search(page, tag.end() if tag else 0)
    if not header:
        return Identity()
    # The first part of the header names the pull request. Later parts can mention others.
    first = re.split(r"\s·\s", header.group(1), maxsplit=1)[0]
    found = PULL_LINK.search(first) or PULL_TEXT.search(plain(first))
    commit = SHA.search(header.group(1))
    head = commit.group(1) if commit else ""
    if found:
        return Identity(found.group(1), int(found.group(2)), head=head)
    repo = re.match(rf"({NAME})[\s,]", plain(first))
    return Identity(repo.group(1) if repo else "", head=head)
