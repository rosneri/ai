"""A made-up pull request: a repository on disk, a GitHub that answers from a file, and a filled draft."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

from case import ToolCase

CARD = """export class CardRepository {
  constructor(private db: Db) {}

  async find(id: string) {
    return this.db.cards.find(id);
  }

  async reissue(cardId: string) {
    const card = await this.db.cards.find(cardId);
    await this.db.cards.update(cardId, { status: "closed" });
    return this.db.cards.insert({ ...card, id: newId() });
  }

  async close(cardId: string) {
    await this.db.cards.update(cardId, { status: "closed" });
  }
}
"""
LOCKED = CARD.replace(
    '    const card = await this.db.cards.find(cardId);\n    await this.db.cards.update(cardId, { status: "closed" });\n',
    "    const card = await this.db.cards.findForUpdate(cardId);\n"
    "    if (!card) throw new CardNotFound(cardId);\n"
    '    if (/^\\d{4}\\s\\w+$/.test(card.label)) log("ok\\n".replace(/(o)/, "\\1\\g<0>"));\n'
    '    await this.db.cards.update(cardId, { status: "reissued" });\n',
)
SERVICE = """import { CardRepository } from "./card.repository";

export class TransferService {
  constructor(private cards: CardRepository) {}

  async send(cardId: string, cents: number) {
    const card = await this.cards.find(cardId);
    return pay(card, cents);
  }
}
"""
TEST = 'it("reissues a card", async () => {\n  expect(await repo.reissue("a")).toBeDefined();\n});\n'

GH = """#!/usr/bin/env python3
import json, os, sys
answers = json.load(open(os.environ["FAKE_GITHUB"]))
path, _, query = sys.argv[2].partition("?")
if path not in answers:
    sys.exit("gh: Not Found (HTTP 404)")
answer = answers[path]
if isinstance(answer, list) and "page=" in query.replace("per_page=", "") and "&page=1" not in query:
    answer = []
if path.endswith("/pulls"):
    branch = query.split("head=")[1].split("&")[0].split(":")[1]
    answer = [one for one in answer if one["head"]["ref"] == branch]
print(json.dumps(answer))
"""

FLOW = "flowchart LR\n  A[Transfer] --> B[CardRepository]:::high\n  B -.->|writes| C[(cards)]\n  classDef high fill:#ffc9c9,color:#1f2328"
LANES = "sequenceDiagram\n  participant A as Request A\n  participant B as Request B\n  A->>B: read card"


def diagram(source: str = FLOW) -> str:
    return f'<pre class="mermaid">{source.replace("&", "&amp;").replace("<", "&lt;")}</pre>'


def step(title: str) -> str:
    return f"<section><h2>{title}</h2><ul><li>A transfer must reach one card.</li></ul><figure>{diagram()}<figcaption>Flowchart</figcaption></figure></section>"


def filled(files: str = "", more: str = "") -> str:
    """A draft with everything in it."""
    files = files or (
        '<table data-tier="close"><tr data-file="src/card.repository.ts"><td>Holds the lock.</td><td>The timeout.</td></tr></table>'
        '<table data-tier="skim"><tr data-file="src/card.repository.spec.ts"><td>One case.</td></tr></table>'
        '<table data-tier="skip"><tr data-file="package-lock.json"><td>Generated.</td></tr></table>'
    )
    return f"""<main>
<!-- a note for the writer -->
<section id="lesson">{step("The pieces")}{step("What happens today")}</section>
<section id="story">{step("The case")}</section>
<section id="technical">{step("The files")}</section>
<section id="tldr"><ul><li>A reissue locks the card row.</li><li>A transfer waits for it.</li></ul></section>
<section id="why" data-ticket="Read."><p><b>Transfers fail while a card is reissued.</b></p>
  <ul><li data-how="said"><q>12 failures a week</q>, says the description.</li></ul></section>
<section id="journey">{diagram(LANES)}</section>
<section id="impact">{diagram()}
  <ul data-nodes><li data-node="A" data-at="src/transfer.service.ts:6">Transfer</li></ul>
  <h3>Changes and risks</h3>
  <table>
    <tr data-risk="high" data-how="seen" data-at="src/card.repository.ts:9" data-node="B">
      <td><code>CardRepository.reissue</code></td><td><ul><li>Direct: <code>TransferService.send</code></li></ul></td>
      <td><ul><li><b>Risk:</b> a payout reaches the wrong card.</li></ul></td><td><ul><li>A transfer runs during the reissue.</li></ul></td>
    </tr>
  </table></section>
<section id="matters">
  <article data-risk="high" data-kind="Business logic" data-how="seen" data-at="src/card.repository.ts:9">
    <h4>A card row is locked</h4>
    <ul><li>The repository locks the row.</li></ul>
    <pre data-at="src/card.repository.ts:8-13"></pre>
    <figure>{diagram()}<figcaption>Flowchart</figcaption></figure>
    <details><ul><li>The lock covers <code>cards</code> only.</li></ul></details>
  </article>
  <article data-risk="medium" data-kind="Decision" data-how="guess">
    <h4>Transfers read without a lock</h4>
    <ul><li>The service only reads.</li></ul>
    <pre data-at="src/transfer.service.ts:6-9"></pre>
  </article>
</section>
<section id="files">{files}</section>
<section id="arch">{diagram()}</section>
<section id="data" data-none="No table changes."></section>
<section id="modules">{diagram()}</section>
<section id="api" data-none="No endpoint changes."></section>
<section id="risks">
  <article data-risk="high" data-how="guess"><h4>A long lock blocks payouts</h4><ul><li>Nothing limits it.</li></ul></article>
  <h3>Questions for the author</h3><ul><li>How long can the lock last?</li></ul></section>
<section id="notread"><ul><li>Callers in the admin app.</li></ul></section>
{more}
</main>
"""


class PullCase(ToolCase):
    """acme/api#7 changes card.repository.ts. main can move on, and the branch can be rebased."""

    def setUp(self) -> None:
        super().setUp()
        os.environ.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="Dana",
            GIT_AUTHOR_EMAIL="dana@example.com",
            GIT_COMMITTER_NAME="Dana",
            GIT_COMMITTER_EMAIL="dana@example.com",
            PRG_BROWSER="none",
        )
        tools = self.home / "bin"
        tools.mkdir()
        (tools / "gh").write_text(GH, encoding="utf-8")
        (tools / "gh").chmod(0o755)
        os.environ["PATH"] = f"{tools}{os.pathsep}{os.environ['PATH']}"
        self.answers_file = self.home / "github.json"
        os.environ["FAKE_GITHUB"] = str(self.answers_file)
        self.github = self.home / "github.com" / "acme" / "api.git"
        self.github.parent.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(self.github)], check=True)
        self.repo = self.home / "code" / "api"
        self.repo.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", str(self.github))
        self.commit("start", {"src/card.repository.ts": CARD, "src/transfer.service.ts": SERVICE, "package-lock.json": "{}\n"})
        self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", "-c", "lock")
        files = {"src/card.repository.ts": LOCKED, "src/card.repository.spec.ts": TEST, "package-lock.json": '{"a": 1}\n'}
        self.commit("lock the card row", files)
        self.pull = {
            "number": 7,
            "title": "Lock the card row",
            "state": "open",
            "draft": False,
            "merged": False,
            "merge_commit_sha": None,
            "body": "Support sees **12 failures** a week. Fixes DEV-42.",
            "html_url": "https://github.com/acme/api/pull/7",
            "user": {"login": "dana"},
            "base": {"ref": "main", "sha": "", "repo": {"full_name": "acme/api", "private": True}},
            "head": {"ref": "lock", "sha": "", "repo": {"full_name": "acme/api"}},
        }
        self.comments: list[dict] = []
        self.line_comments: list[dict] = []
        self.push()

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, f"git {args}: {done.stderr}")
        return done.stdout.strip()

    def commit(self, title: str, files: "dict[str, str | None]") -> str:
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.unlink() if text is None else path.write_text(text, encoding="utf-8")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", title)
        return self.git("rev-parse", "HEAD")

    def push(self, pull: bool = True) -> str:
        """Publish the branch, and make GitHub answer with it."""
        head = self.git("rev-parse", "HEAD")
        branch = self.pull["head"]["ref"]
        self.git("push", "-q", "-f", "origin", f"HEAD:refs/heads/{branch}", "HEAD:refs/pull/7/head")
        self.pull["head"]["sha"] = head
        self.pull["base"]["sha"] = self.git("rev-parse", f"origin/{self.pull['base']['ref']}")
        self.answer(pull)
        return head

    def answer(self, pull: bool = True) -> None:
        at = "repos/acme/api"
        answers: dict = {f"{at}/pulls": [self.pull] if pull else []}
        if pull:
            answers.update({
                f"{at}/pulls/7": self.pull,
                f"{at}/issues/7/comments": self.comments,
                f"{at}/pulls/7/comments": self.line_comments,
                f"{at}/pulls/7/reviews": [],
            })  # fmt: skip
        self.answers_file.write_text(json.dumps(answers), encoding="utf-8")

    def main_moves(self, files: "dict[str, str | None]") -> None:
        """Someone else's work lands on main."""
        branch = self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("switch", "-q", "main")
        self.commit("someone else's work", files)
        self.git("push", "-q", "origin", "main")
        self.git("switch", "-q", branch)

    def start(self, ref: str = "https://github.com/acme/api/pull/7", *more: object, code: int = 0) -> str:
        done = self.run_tool("start.py", ref, *more)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        found = re.search(r"^DRAFT   (.+)$", done.stdout, re.M)
        self.draft = Path(found.group(1)) if found else None
        return done.stdout

    def finish(self, text: str = "", code: int = 0) -> str:
        if text:
            self.draft.write_text(text, encoding="utf-8")
        done = self.run_tool("finish.py", self.draft)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        self.guide = Path(re.search(r"^(?:GUIDE|COMPLETE)\s+(.+)$", done.stdout, re.M).group(1))
        return done.stdout

    def write(self, **parts: str) -> str:
        """A whole first guide."""
        self.start()
        self.finish(filled(**parts))
        return self.page()

    def page(self) -> str:
        return self.guide.read_text(encoding="utf-8")

    def edit(self, *changes: "tuple[str, str]") -> str:
        """Change the draft as Claude would."""
        text = self.draft.read_text(encoding="utf-8")
        for old, new in changes:
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        self.draft.write_text(text, encoding="utf-8")
        return text


def main() -> None:
    """python3 lab.py OUT writes the guide of the made-up pull request, and one of a second run, for the browser tests."""
    import shutil
    import sys

    class Lab(PullCase):
        def runTest(self) -> None:
            out = Path(sys.argv[1]).resolve()
            out.mkdir(parents=True, exist_ok=True)
            self.write()
            shutil.copyfile(self.guide, out / "first.html")
            files = {"src/card.repository.ts": LOCKED.replace("findForUpdate(cardId)", "findForUpdate(cardId, 500)")}
            self.commit("limit the wait", files)
            self.push()
            self.start()
            text = re.sub(r' data-lost="[^"]*"', "", self.draft.read_text(encoding="utf-8"))
            text = text.replace("Nothing limits it.", "It is limited to 500 ms.")
            self.finish(text.replace('<article data-risk="medium"', '<article data-settled="Checked." data-risk="medium"'))
            shutil.copyfile(self.guide, out / "second.html")
            shutil.copytree(self.repo, out / "repo", dirs_exist_ok=True)

    lab = Lab()
    lab.setUp()
    try:
        lab.runTest()
    finally:
        lab.doCleanups()


if __name__ == "__main__":
    main()
