#!/usr/bin/env python3
"""Restamp existing PR review HTML files with the current template chrome.

Keeps <title> and <main>. Replaces head, sidebar, and scripts from template.html.
Also applies small content migrations that the current template expects:
section classes, the Not affected group, the Suggestions slot, Go to cells
without diffs, a Human-mode shell when the guide has no Lesson or Story yet,
and an empty Technical path when that walk is missing.

Usage:
  python3 refresh.py [--dry-run] [PATH ...]

PATH is a guide .html file or a directory of them. With no PATH, refresh
~/Developer/tickets/*/reviews/*.html and ~/pr-review-guides/*.html.

Every guide that changes is saved first. versions.py lists the saved versions
and goes back to one. A guide that cannot be refreshed safely is left as it is
and reported, and the others are still refreshed. Exit code 1 means at least
one guide failed.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

from guides import TEMPLATE, default_roots, html_files, looks_like_guide, read_whole, write_whole
from versions import announce, first_copy, keep

SECTION_IDS = {
    "tldr",
    "why",
    "journey",
    "impact",
    "matters",
    "files",
    "arch",
    "data",
    "modules",
    "api",
    "risks",
    "rcomments",
    "suggestions",
    "notread",
    "notaffected",
}

SUGGESTIONS_BLOCK = """        <details class="sec" id="suggestions" data-na open>
          <summary>Suggestions</summary>
          <p class="na">Code review not requested.</p>
        </details>
"""

NOTAFFECTED_BLOCK = """        <details class="sec" id="notaffected" hidden>
          <summary>Not affected by this PR</summary>
          <p class="note">
            Sections the PR does not touch, kept here so the affected ones come first.
          </p>
        </details>
"""

HUMAN_BLOCK = """        <div class="modes" id="modes">
          <button type="button" data-mode="human">Human</button>
          <button type="button" data-mode="detailed">Detailed</button>
        </div>
        <div id="human">
          <div class="paths" id="paths">
            <button type="button" data-path="lesson">Lesson</button>
            <button type="button" data-path="story">Story</button>
            <button type="button" data-path="technical">Technical</button>
          </div>
          <div class="walk" id="lesson"></div>
          <div class="walk" id="story" hidden></div>
          <div class="walk" id="technical" hidden></div>
          <div class="walknav">
            <button type="button" id="walkback">Back</button>
            <span id="walkpos"></span>
            <button type="button" id="walknext">Next</button>
            <button type="button" id="walkall">Show all steps</button>
          </div>
        </div>
"""


def chrome_hash(template: str) -> str:
    head = re.search(r"<head>.*?</head>", template, re.S)
    aside = re.search(r"<aside>.*?</aside>", template, re.S)
    scripts = re.findall(r"<script>.*?</script>", template, re.S)
    blob = (head.group(0) if head else "") + (aside.group(0) if aside else "") + "".join(scripts)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


class RefreshError(Exception):
    """The guide cannot be refreshed without a risk to its content."""


def extract_main(html: str) -> str | None:
    """The guide's <main>. More than one <main> tag means unescaped code: refuse, do not cut."""
    opens = re.findall(r"<main\b[^>]*>", html, re.I)
    closes = re.findall(r"</main\s*>", html, re.I)
    if not opens or not closes:
        return None
    if len(opens) > 1 or len(closes) > 1:
        raise RefreshError("the review holds an unescaped <main> or </main> tag")
    m = re.search(r"<main\b[^>]*>.*</main\s*>", html, re.S | re.I)
    return m.group(0) if m else None


def code_blocks(html: str) -> list[str]:
    """Every code block and diagram source, byte for byte."""
    return re.findall(r"<pre\b[^>]*>.*?</pre>", html, re.S | re.I)


def swap(pattern: str, new: str, text: str) -> str:
    """Replace the first match with `new` as it is. A plain re.sub reads backslashes in `new`."""
    return re.sub(pattern, lambda _match: new, text, count=1, flags=re.S)


def extract_title(html: str) -> str | None:
    m = re.search(r"<title>.*?</title>", html, re.S | re.I)
    return m.group(0) if m else None


def add_sec_class(main: str) -> str:
    def repl(m: re.Match[str]) -> str:
        tag = m.group(0)
        idm = re.search(r'\bid="([^"]+)"', tag)
        if not idm:
            return tag
        sid = idm.group(1)
        if sid not in SECTION_IDS and not sid.startswith("extra-"):
            return tag
        cm = re.search(r'\bclass="([^"]*)"', tag)
        if cm:
            classes = cm.group(1).split()
            if "sec" in classes:
                return tag
            return tag.replace(cm.group(0), 'class="sec ' + cm.group(1) + '"', 1)
        return tag.replace("<details", '<details class="sec"', 1)

    return re.sub(r"<details\b[^>]*>", repl, main)


def strip_goto_diffs(main: str) -> str:
    m = re.search(
        r'(<details\b[^>]*\bid="impact"[^>]*>)(.*?)(</details>)',
        main,
        re.S,
    )
    if not m or not re.search(r"<th>\s*Go to\s*</th>", m.group(2)):
        return main

    def strip_cell(cell: str) -> str:
        cell = re.sub(r'<div class="snipwrap">.*?</div>', "", cell, flags=re.S)
        cell = re.sub(r'<div class="dview"[^>]*>.*?</div>', "", cell, flags=re.S)
        cell = re.sub(r'<pre class="snip">.*?</pre>', "", cell, flags=re.S)
        return cell

    def strip_row(row: re.Match[str]) -> str:
        html = row.group(0)
        cells = list(re.finditer(r"<td\b[^>]*>.*?</td>", html, re.S))
        if len(cells) < 2:
            return html
        last = cells[-1]
        return html[: last.start()] + strip_cell(last.group(0)) + html[last.end() :]

    body = re.sub(r"<tr\b[^>]*>.*?</tr>", strip_row, m.group(2), flags=re.S)
    return main[: m.start()] + m.group(1) + body + m.group(3) + main[m.end() :]


def ensure_suggestions(main: str) -> str:
    if re.search(r'\bid="suggestions"', main):
        return main
    if re.search(r'\bid="notread"', main):
        return re.sub(
            r'(<details\b[^>]*\bid="notread")',
            SUGGESTIONS_BLOCK + r"        \1",
            main,
            count=1,
        )
    return main.replace("</main>", SUGGESTIONS_BLOCK + "      </main>", 1)


def ensure_notaffected(main: str) -> str:
    if re.search(r'\bid="notaffected"', main):
        return main
    return main.replace("</main>", NOTAFFECTED_BLOCK + "      </main>", 1)


def ensure_technical(main: str) -> str:
    if not re.search(r'\bid="human"', main):
        return main
    if 'data-path="story"' in main and 'data-path="technical"' not in main:
        main = main.replace(
            '<button type="button" data-path="story">Story</button>',
            '<button type="button" data-path="story">Story</button>\n'
            '            <button type="button" data-path="technical">Technical</button>',
            1,
        )
    if not re.search(r'\bid="technical"', main) and '<div class="walknav">' in main:
        main = main.replace(
            '<div class="walknav">',
            '<div class="walk" id="technical" hidden></div>\n          <div class="walknav">',
            1,
        )
    return main


def ensure_human(main: str) -> str:
    if re.search(r'\bid="human"', main):
        return ensure_technical(main)
    if re.search(r'<div class="meta ws">.*?</div>', main, re.S):
        return re.sub(
            r'(<div class="meta ws">.*?</div>)',
            r"\1\n" + HUMAN_BLOCK,
            main,
            count=1,
            flags=re.S,
        )
    return ensure_technical(
        re.sub(r"(<main\b[^>]*>)", r"\1\n" + HUMAN_BLOCK, main, count=1)
    )


def upgrade_main(main: str) -> str:
    inner = main
    inner = add_sec_class(inner)
    inner = strip_goto_diffs(inner)
    inner = ensure_suggestions(inner)
    inner = ensure_notaffected(inner)
    inner = ensure_human(inner)
    return inner


def restamp(html: str, template: str, digest: str) -> str | None:
    if not looks_like_guide(html):
        return None
    main = extract_main(html)
    title = extract_title(html)
    if not main or "<details" not in main:
        return None
    out = template
    if title:
        out = swap(r"<title>.*?</title>", title, out)
    out = out.replace('data-prg-chrome=""', f'data-prg-chrome="{digest}"', 1)
    new_main = upgrade_main(main)
    # Filled guides still keep the template comment, which names {{SLOTS}}.
    if re.search(r"<h1>\s*\{\{", new_main):
        return None
    out = swap(r"<main\b[^>]*>.*?</main>", new_main, out)
    verify(main, new_main, out)
    return out


def verify(old_main: str, new_main: str, out: str) -> None:
    """The refresh must keep every code block, except diffs that leave the Go to column."""
    if new_main not in out:
        raise RefreshError("the new page does not hold the review as written")
    kept = code_blocks(strip_goto_diffs(old_main))
    if code_blocks(new_main) != kept:
        raise RefreshError("the refresh would change code in the review")
    if len(re.findall(r"<details\b", new_main)) < len(re.findall(r"<details\b", old_main)):
        raise RefreshError("the refresh would drop a section")


def refresh_file(path: Path, template: str, digest: str, dry_run: bool) -> str:
    """Refresh one guide and say what happened: skip, ok, would or wrote."""
    if path.suffix != ".html":
        return "skip"
    html = read_whole(path)
    new = restamp(html, template, digest)
    if new is None:
        return "skip"
    if new == html:
        return "ok"
    if dry_run:
        return "would"
    announce(first_copy([path]))
    keep(path)
    write_whole(path, new, same_age=True)
    return "wrote"


def collect(paths: list[Path]) -> list[Path]:
    """Every guide file once, in order."""
    files: dict[Path, Path] = {}
    for path in paths:
        for file in html_files(path) if path.is_dir() else [path]:
            files.setdefault(file.resolve(), file)
    return list(files.values())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    template = TEMPLATE.read_text(encoding="utf-8")
    digest = chrome_hash(template)
    missing = [p for p in args.paths if not p.exists()]
    for path in missing:
        print(f"fail  {path} (no such file or folder)", file=sys.stderr)
    files = collect([p for p in args.paths if p.exists()] if args.paths else default_roots())
    if not files:
        print("No HTML guides found.", file=sys.stderr)
        return 1

    counts = {"wrote": 0, "would": 0, "ok": 0, "skip": 0}
    failed = len(missing)
    for path in files:
        try:
            result = refresh_file(path, template, digest, args.dry_run)
        except (OSError, UnicodeError, RefreshError) as err:
            print(f"fail  {path} (left as it is: {err})", file=sys.stderr)
            failed += 1
            continue
        counts[result] += 1
        note = " (not a filled review guide)" if result == "skip" else ""
        print(f"{result:<5} {path}{note}")
    changed = f"{counts['would']} to update" if args.dry_run else f"{counts['wrote']} updated"
    print(f"{changed}, {counts['ok']} already current, {counts['skip']} skipped, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
