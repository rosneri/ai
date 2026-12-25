#!/usr/bin/env python3
"""A made-up guide with every part filled, for the tests.

python3 sample.py OUT [--title TITLE] writes one, before refresh.py adds the design.
"""
from __future__ import annotations

import argparse
import re
import sys
from html import escape
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills" / "pr-review-guide"
sys.path.insert(0, str(SKILL))

EDITOR = "cursor://file/Users/me/tickets/DEV-42/api/src"
SHA = "7bdf649c1a2b3c4d5e6f708192a3b4c5d6e7f809"

# Backslashes, \1 and \n broke refresh before version 0.2.0. Keep them here.
DIFF = r"""@@ -40,6 +40,8 @@ export class CardRepository {
   async reissue(cardId: string) {
-    const card = await this.db.cards.find(cardId);
-    await this.db.cards.update(cardId, { status: "closed" });
+    const card = await this.db.cards.findForUpdate(cardId);
+    if (!card) throw new CardNotFound(cardId);
+    if (/^\d{4}\s\w+$/.test(card.label)) this.log.info("ok\n".replace(/(o)/, "\1\g<0>"));
+    await this.db.cards.update(cardId, { status: "reissued" });
     return this.db.cards.insert({ ...card, id: newId() });
   }"""

FLOW = """flowchart LR
  A[Transfer]:::changed --> B[CardRepository]:::high
  B -.->|writes| C[(cards)]
  classDef high fill:#ffc9c9,stroke:#cf222e,color:#1f2328
  classDef changed stroke-width:3px"""
SEQUENCE = """sequenceDiagram
  participant A as Request A
  participant B as Request B
  A->>B: read card
  B->>A: reissue card
  A->>B: write transfer"""
TABLES = """erDiagram
  CARD ||--o{ TRANSFER : receives
  CARD {
    string id
    string status
  }"""


def diagram(source: str) -> str:
    return f'<pre class="mermaid">{escape(source, quote=False)}</pre>'


def figure(source: str, caption: str) -> str:
    return f'<figure class="viz">{diagram(source)}<figcaption>{caption}</figcaption></figure>'


def points(*lines: str) -> str:
    return '<ul class="pts">' + "".join(f"<li>{line}</li>" for line in lines) + "</ul>"


def chip(level: str) -> str:
    return f'<span class="chip {level}">{level.title()}</span>'


def buttons(line: int) -> str:
    return (
        f'<span class="acts"><a class="btn" href="{EDITOR}/card.repository.ts:{line}">Open file</a>'
        '<a class="btn" href="#f-src-card-repository-ts">Review</a></span>'
    )


def walk(name: str, titles: list[str]) -> str:
    steps = []
    for number, title in enumerate(titles, 1):
        steps.append(
            f'<section class="step" id="{name}-{number}"><h2>{number}. {title}</h2>'
            + points("A transfer must reach one card.", "The old card closes last.")
            + figure(FLOW, f"Flowchart: {title.lower()}")
            + "</section>"
        )
    return "\n".join(steps)


def matter(level: str, kind: str, title: str, diff: str, line: int) -> str:
    return (
        f'<div class="card"><h4>{chip(level)} {kind}: {title}</h4><div class="matter">'
        + points("The repository locks the card row.", "A second transfer waits.")
        + '<div class="snipwrap"><pre class="snip"><code data-lang="diff" data-file="src/card.repository.ts">'
        + escape(diff, quote=False)
        + "</code></pre></div>"
        + f'<a class="file" href="{EDITOR}/card.repository.ts:{line}">src/card.repository.ts:{line}</a>'
        + figure(FLOW, "Flowchart: the lock")
        + '<details class="more"><summary>Details</summary>'
        + points("The lock covers <code>cards</code> only.")
        + "</details></div></div>"
    )


def impact_row(name: str, level: str) -> str:
    cells = [
        f"<code>{name}</code>",
        points("Direct: <code>TransferService.send</code>"),
        chip(level),
        points("<b>Risk:</b> a payout reaches the wrong card."),
        points("A transfer runs during the reissue."),
        buttons(44),
    ]
    return "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def slots(title: str, diff: str, sha: str) -> dict[str, str]:
    file = f'<a class="file" href="{EDITOR}/card.repository.ts:1">src/card.repository.ts</a>'
    return {
        "TITLE": escape(title),
        "REPO": "acme/api",
        "PR_NUMBER": "3318",
        "PR_REF": '<a href="https://github.com/acme/api/pull/3318">#3318</a>',
        "LINK_MODE": "links open in Cursor",
        "BASE": "main",
        "HEAD": "dev-42-reissue",
        "SHA": sha,
        "WORKSPACE_LINK": "",
        "LESSON": walk("lesson", ["The pieces", "Today", "This PR", "The new rules", "Where to look"]),
        "STORY": walk("story", ["The case", "The outcome", "The job", "The risky moment", "The code"]),
        "TECHNICAL": walk("technical", ["The files", "The decision", "The write", "The risky code"]),
        "TLDR": "<li>A reissue locks the card row.</li><li>A transfer waits for it.</li>",
        "SIZE_FILES": "9",
        "SIZE_ADD": "412",
        "SIZE_DEL": "88",
        "PCT_SRC": "55",
        "PCT_TEST": "33",
        "PCT_OTHER": "12",
        "SRC_FILES": "4",
        "SRC_ADD": "230",
        "SRC_DEL": "45",
        "TEST_FILES": "3",
        "TEST_ADD": "140",
        "TEST_DEL": "25",
        "OTHER_FILES": "2",
        "OTHER_ADD": "42",
        "OTHER_DEL": "18",
        "NT_FILES": "6",
        "NT_ADD": "272",
        "NT_DEL": "63",
        "SIZE_RULE": "Paths with .spec.",
        "TEST_FILE_LIST": "src/card.repository.spec.ts",
        "WHY_SUMMARY": "Transfers fail while a card is reissued.",
        "WHY_BULLETS": '<li><span class="chip low">stated</span> Support sees 12 failures a week.</li>',
        "WHY_SOURCE": "PR description",
        "DIAGRAM_JOURNEY": diagram(SEQUENCE),
        "DIAGRAM_IMPACT": diagram(FLOW),
        "IMPACT_JUMP": f'<div class="jump" data-node="B"><b>CardRepository</b> {buttons(44)}</div>',
        "DIAGRAM_TEMPORAL": diagram(SEQUENCE),
        "TEMPORAL_JUMP": f'<div class="jump" data-label="Request A"><b>Request A</b> {buttons(44)}</div>',
        "IMPACT_ROWS": impact_row("CardRepository.reissue", "high") + impact_row("CARD_LOCK_MS", "low"),
        "MATTERS": matter("high", "Business logic", "a card row is locked", diff, 44)
        + matter("medium", "Decision", "row lock, not a queue", diff, 47),
        "FILES_CLOSE": f'<tr id="f-src-card-repository-ts"><td>{file}</td><td>Holds the lock.</td><td>The timeout.</td></tr>',
        "FILES_SKIM": f'<tr id="f-src-card-dto-ts"><td>{file}</td><td>One new field.</td></tr>',
        "FILES_SKIP": "<li><code>package-lock.json</code>: generated.</li>",
        "DIAGRAM_ARCH": diagram(FLOW),
        "DIAGRAM_DATA": diagram(TABLES),
        "DIAGRAM_MODULES": diagram(FLOW),
        "API_TABLE": "<table><tr><th>Method</th><th>Path</th></tr><tr><td>POST</td><td>/cards/:id</td></tr></table>",
        "RISKS": f'<div class="card"><h4>{chip("high")} Risk: lock timeout</h4>{points("A long lock blocks payouts.")}</div>',
        "REVIEWER_COMMENTS": '<div class="card rc" data-action="ask"><h4>'
        + f'{chip("medium")} <span class="who">Dana (human)</span></h4>{points("<b>Said:</b> why not a queue?")}</div>',
        "SUGGESTIONS": '<p class="na">Code review not requested.</p>',
        "EXTRA_SECTIONS": "",
        "NOT_READ": "<li>Callers in the admin app.</li>",
    }


def guide(title: str = "Reissue cards without dropping transfers", diff: str = DIFF, sha: str = SHA) -> str:
    """A guide as version 0.5.0 wrote it. The slot names in its comments stay."""
    values = slots(title, diff, sha)
    parts = re.split(r"(<!--.*?-->)", (Path(__file__).parent / "guide-0.5.html").read_text(encoding="utf-8"), flags=re.S)
    for index, part in enumerate(parts):
        if not part.startswith("<!--"):
            parts[index] = re.sub(r"\{\{([A-Z_]+)\}\}", lambda slot: values[slot.group(1)], part)
    return "".join(parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--title", default="Reissue cards without dropping transfers")
    parser.add_argument("--hostile", type=Path, help="text to put in the first step without escaping it")
    options = parser.parse_args()
    page = guide(options.title)
    if options.hostile:
        page = page.replace("A transfer must reach one card.", options.hostile.read_text(encoding="utf-8"), 1)
    options.out.write_text(page, encoding="utf-8")
