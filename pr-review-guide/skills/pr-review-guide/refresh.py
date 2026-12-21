#!/usr/bin/env python3
"""Restamp existing PR review HTML files with the current template chrome.

Keeps <title> and <main>. Replaces head, sidebar, and scripts from template.html.
Also applies small content migrations that the current template expects:
section classes, the Not affected group, the Suggestions slot, Go to cells
without diffs, a Human-mode shell when the guide has no Lesson or Story yet,
and an empty Technical path when that walk is missing.

Usage:
  python3 refresh.py [--dry-run] [--no-backup] [PATH ...]

PATH is a guide .html file or a directory of them. With no PATH, refresh
~/Developer/tickets/*/reviews/*.html and ~/pr-review-guides/*.html.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent
TEMPLATE = SKILL / "template.html"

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


def extract(html: str, tag: str) -> str | None:
    m = re.search(rf"<{tag}\b[^>]*>.*?</{tag}>", html, re.S | re.I)
    return m.group(0) if m else None


def extract_title(html: str) -> str | None:
    m = re.search(r"<title>.*?</title>", html, re.S | re.I)
    return m.group(0) if m else None


def looks_like_guide(html: str) -> bool:
    return "<main" in html and ("Review guide" in html or 'id="tldr"' in html or "<details" in html)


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
    main = extract(html, "main")
    title = extract_title(html)
    if not main or "<details" not in main:
        return None
    out = template
    if title:
        out = re.sub(r"<title>.*?</title>", title, out, count=1, flags=re.S)
    out = out.replace('data-prg-chrome=""', f'data-prg-chrome="{digest}"', 1)
    new_main = upgrade_main(main)
    # Filled guides still keep the template comment, which names {{SLOTS}}.
    if re.search(r"<h1>\s*\{\{", new_main):
        return None
    out = re.sub(r"<main\b[^>]*>.*?</main>", new_main, out, count=1, flags=re.S)
    return out


def collect(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    if not paths:
        home = Path.home()
        paths = list((home / "Developer" / "tickets").glob("*/reviews"))
        extra = home / "pr-review-guides"
        if extra.is_dir():
            paths.append(extra)
    for p in paths:
        if p.is_file() and p.suffix == ".html":
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(p.glob("*.html")))
    # unique, skip backups
    seen = set()
    out = []
    for f in files:
        if f.name.endswith(".bak") or f.name.startswith("."):
            continue
        rp = f.resolve()
        if rp not in seen:
            seen.add(rp)
            out.append(f)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*", type=Path)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-backup", action="store_true")
    args = ap.parse_args()

    template = TEMPLATE.read_text()
    digest = chrome_hash(template)
    files = collect(args.paths)
    if not files:
        print("No HTML guides found.", file=sys.stderr)
        return 1

    changed = skipped = failed = 0
    for path in files:
        html = path.read_text()
        new = restamp(html, template, digest)
        if new is None:
            print(f"skip  {path} (not a filled review guide)")
            skipped += 1
            continue
        if new == html:
            print(f"ok    {path}")
            skipped += 1
            continue
        if args.dry_run:
            print(f"would {path}")
            changed += 1
            continue
        if not args.no_backup:
            bak = path.with_suffix(path.suffix + ".bak")
            bak.write_text(html)
        path.write_text(new)
        print(f"wrote {path}")
        changed += 1
    print(f"{changed} updated, {skipped} skipped, {failed} failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
