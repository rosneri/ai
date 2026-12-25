import json
import os
import re
import time
import unittest
import unittest.mock
from pathlib import Path

from case import ToolCase
from lab import PullCase, filled
from sample import guide

import guides
import sample_page
import tree
from guides import review_in
from opening import open_proof
from proofs import linked
from share import cleaner, without_this_computer


class Copies(PullCase):
    """A copy to send holds the review, and nothing of the person who made it."""

    def share(self, *args: object, code: int = 0) -> str:
        done = self.run_tool("share.py", self.guide, *args)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def everybody(self, yes: bool = True) -> None:
        self.pull["base"]["repo"].update(private=not yes, visibility="public" if yes else "private")
        self.answer()

    def copied(self) -> str:
        return (self.guides / "to-send" / "review-guide-api-7.html").read_text(encoding="utf-8")

    def test_a_public_pull_request(self) -> None:
        self.write()
        self.everybody()
        self.assertIn("COPY", self.share())
        page = self.copied()
        self.assertNotIn(str(self.home), page)
        self.assertNotIn("prg-record", review_in(page) + page.split("</main>")[1].split("<script>")[0])
        self.assertNotIn("http://127", review_in(page))
        before, after = (tree.read(review_in(one))[0] for one in (self.page(), page))
        code = [[node.text() for node in one.walk() if node.tag == "pre"] for one in (before, after)]
        self.assertEqual(*code)
        self.assertEqual(before.text().split(), after.text().split())
        self.assertIn('href="https://github.com/acme/api/blob/', page)

    def test_code_that_is_not_public_needs_a_yes(self) -> None:
        self.write()
        for prepare, words in ((lambda: self.everybody(False), "is private"), (lambda: self.answers_file.write_text("{}"), "not known")):
            prepare()
            said = self.share(code=2)
            self.assertIn(words, said)
            self.assertFalse((self.guides / "to-send").exists())
        self.assertIn("CAREFUL", self.share("--yes"))
        self.assertTrue(self.copied())

    def test_a_branch_that_nobody_else_has(self) -> None:
        self.everybody()
        self.answer(pull=False)
        self.start("lock", "--repo", self.repo)
        self.finish(filled(), code=1)  # There is no description now.
        self.assertIn("not known", self.share(code=2))

    def test_paths_links_and_news_stay_here(self) -> None:
        self.write()
        self.everybody()
        words = f"Read {self.repo}/src/card.repository.ts, ~/Developer/tickets/DEV-42/notes.md and {self.home}/private.txt, not /etc/hosts."
        page = self.page().replace("A transfer must reach one card.", f'{words} <a href="/g/abc">Other</a> <a href="guide-x.html">Next</a>', 1)
        page = page.replace("<h4>", '<h4 data-news="new">', 1)
        self.guide.write_text(page, encoding="utf-8")
        self.share()
        review = review_in(self.copied())
        self.assertIn("Read src/card.repository.ts, a folder on another computer and a folder on another computer, not /etc/hosts.", review)
        self.assertIn("<span>Other</span> <span>Next</span>", review)
        self.assertNotIn("data-news", review)

    def test_paths_in_every_form(self) -> None:
        home, tilde = str(self.home), f"~/{self.repo.relative_to(self.home)}"
        forms = [f"cursor://file{self.repo}/src/a.ts:3", f"-I{home}/include", f"{tilde}/src/b.ts", home.replace("/", "-") + "-code", f"vscode://file/Users/other/c.ts", "~/pr-review-guides/x.html"]
        link = f'<a href="https://x.dev/?file={home}/d.txt">Log</a>'
        self.write()
        words = f"{' and '.join(forms)}, {link}, but ~ 5 s."
        self.guide.write_text(self.page().replace("A transfer must reach one card.", words, 1), encoding="utf-8")
        self.everybody()
        self.share()
        review = review_in(self.copied())
        self.assertNotIn(home, review)
        self.assertNotIn(home.replace("/", "-"), review)
        self.assertNotIn("Users/other", review)
        self.assertIn("src/a.ts:3 and ", review)
        self.assertIn(" and src/b.ts and ", review)
        self.assertIn("but ~ 5 s.", review)

    def test_code_that_names_a_folder_of_this_computer(self) -> None:
        self.commit("a path", {"src/card.repository.ts": f'const at = "{self.repo}/src/x"; // ~/pr-review-guides\n' + "a;\n" * 14})
        self.push()
        self.start("7", "--repo", self.repo)
        diagram = "A[Reads ~/pr-review-guides now]"
        self.finish(filled().replace("A[Transfer]", diagram).replace("src/card.repository.ts:8-13", "src/card.repository.ts:1-3"))
        self.everybody()
        self.share()
        main = tree.read(review_in(self.copied()))[0]
        code = "".join(node.text() for node in main.walk() if node.tag == "pre" and "mermaid" not in node.classes())
        self.assertIn(f'"{self.repo}/src/x"; // ~/pr-review-guides', code)
        self.assertIn("A[Reads a folder on another computer now]", main.text())

    def test_code_that_claude_wrote(self) -> None:
        self.write()
        command = f"cd {self.home}/secret client/api && npm test"
        page = self.page().replace("<li>The repository locks the row.</li>", f"<li><code>cat {self.home}/My Notes/pay.txt</code></li><li><pre>{command}</pre></li>", 1)
        self.guide.write_text(page, encoding="utf-8")
        self.share("--yes")
        review = review_in(self.copied())
        for word in (str(self.home), "secret", "Notes", "pay.txt"):
            self.assertNotIn(word, review)

    def test_cleaning_leaves_other_text_alone(self) -> None:
        clean = cleaner([Path("/app")], [Path("/tmp")])
        for text in ("GET /app/cards and /app, import /src/main.ts", "Writes to /tmp/cache.json"):
            self.assertEqual(clean(text), text)
        clean = cleaner([], [Path("/home/x")])
        self.assertEqual(clean("B -->|/home/x/a| Z{/home/x/b}"), "B -->|a folder on another computer| Z{a folder on another computer}")
        with unittest.mock.patch.dict(os.environ, HOME="/home/x"):
            clean = cleaner([], [])
        self.assertEqual(clean("src/home/x/page.ts, https://x.dev/home/x/p"), "src/home/x/page.ts, https://x.dev/home/x/p")
        self.assertEqual(clean('In "/home/x/My Notes/a.txt" now'), 'In "a folder on another computer" now')

    def test_a_home_behind_a_link(self) -> None:
        (self.home / "real" / "ann").mkdir(parents=True)
        (self.home / "h").symlink_to(self.home / "real" / "ann")
        with unittest.mock.patch.dict(os.environ, HOME=str(self.home / "h")):
            clean = cleaner([], [])
        self.assertEqual(clean(f"See {self.home}/real/ann/private.txt."), "See a folder on another computer")

    def test_lists_of_words_stay_whole(self) -> None:
        text = "<dl><dt>Lock</dt><dd>one</dd><dd>two</dd><dt>B</dt><dd>three</dd></dl>"
        main = tree.read(f"<main>{text}</main>")[0]
        without_this_computer(main, lambda text, code=False: text)
        self.assertIn(text, tree.write(main))

    def test_a_copy_is_nobodys_guide(self) -> None:
        self.write()
        self.everybody()
        self.share("--to", self.guides / "copy.html")
        done = self.run_tool("find.py", "--repo", "acme/api", "--pr", "7")
        self.assertNotIn("copy.html", done.stdout)
        self.assertIn("made to be sent", self.run_tool("serve.py", self.guides / "copy.html").stderr)
        self.assertIn("cannot replace", self.share("--to", self.guide, code=1))

    def test_a_guide_from_an_old_version(self) -> None:
        self.guide = self.page_file("guide-old-1.html", guide())
        self.share("--yes")
        text = next((self.guides / "to-send").iterdir()).read_text(encoding="utf-8")
        self.assertNotIn("/Users/me", text)
        self.assertNotIn("links open in", text)
        self.assertIn(r'.replace(/(o)/, "\1\g&lt;0&gt;")', text)

    def page_file(self, name: str, text: str) -> Path:
        return ToolCase.page(self, name, text)


class Proofs(PullCase):
    """A guide links to the recorded proofs of its pull request."""

    def proof(self, name: str, commit: str, folder: str = "out") -> Path:
        place = self.repo / folder / name
        place.mkdir(parents=True)
        run = {"commit": commit, "startedAt": f"2026-12-25T0{len(name)}:00", "flows": [{"verdict": "proved"}, {"verdict": "failed"}]}
        (place / "run.json").write_text(json.dumps(run), encoding="utf-8")
        (place / "summary.md").write_text("# Proof run, now\n\nProved 1 of 2 flows against local (x), commit a.\n", encoding="utf-8")
        return place

    def test_links_in_the_pull_request(self) -> None:
        text = """[The **proof**](https://x.dev/a/index.html), recorded proof: https://claude.ai/artifact/abc.
https://github.com/rosneri/proof-recipe/pull/20 is a [proposal](https://x.dev/T), a proof of concept https://x.dev/c, waterproof https://x.dev/d
```
proof https://x.dev/code
```
https://github.com/user-attachments/files/1/proof.zip"""
        self.assertEqual([one["url"] for one in linked(text, "")], ["https://x.dev/a/index.html", "https://claude.ai/artifact/abc", "https://github.com/user-attachments/files/1/proof.zip"])

    def test_words_that_name_a_link(self) -> None:
        for text in (
            "**Recorded proof:** [open the run](https://x.dev/1)",
            "| Proof | [open](https://x.dev/1) |",
            "Recorded proof [here](https://x.dev/1)",
            "**Proof** - [open](https://x.dev/1)",
            "Recorded proof:\nhttps://x.dev/1",
            "## Proof\n1. [open](https://x.dev/1)",
            "<!-- link your proof: https://x.dev/2 -->proof https://x.dev/1",
            "## Recorded proof\n\n[open](https://x.dev/1)",
            "The [proof][1]\n\n[1]: https://x.dev/1",
            '<a class="x" href="https://x.dev/1">Proof</a>',
        ):
            self.assertEqual([one["url"] for one in linked(text, "")], ["https://x.dev/1"], text)
        self.assertEqual(linked("The proof is long, see [the docs](https://x.dev/1)\n## Proof\nRead [the docs](https://x.dev/1) first", ""), [])

    def test_a_text_that_wants_to_be_slow(self) -> None:
        for part in ("[a](https://x", '<a href="https://x ', "[[[[", "https://x", "![", "<a ", "[a][", "[a]: "):
            start = time.monotonic()
            linked(part * (65_000 // len(part)), "")
            self.assertLess(time.monotonic() - start, 5, part)
        start = time.monotonic()
        linked("# " + "<" * 13_000 + "\n" + "http://x\n" * 770, "")
        self.assertLess(time.monotonic() - start, 5)

    def test_addresses_that_lead_nowhere(self) -> None:
        self.assertEqual(linked("proof http://[HOST]:8080/x and [Recorded proof](http://[x/y)", ""), [])
        self.assertEqual(linked("living proof https://x.dev/a\nburden of proof: https://x.dev/b\n[Proof of work](https://x.dev/c)", ""), [])
        self.pull["body"] += " Try it: http://[HOST]:8080/health [Recorded proof](http://[x/y)"
        self.write()

    def test_many_links_leave_room_for_your_own(self) -> None:
        self.pull["body"] += "".join(f"\n[proof {at}](https://x.dev/{at})" for at in range(9))
        self.answer()
        self.proof("run", self.git("rev-parse", "--short", "HEAD"))
        self.assertIn("proof         out/run", self.start("7", "--repo", self.repo))

    def test_a_run_in_the_repository_is_not_yours(self) -> None:
        self.proof("fake", self.git("rev-parse", "--short", "HEAD"))
        self.git("add", "-f", "out")
        self.git("commit", "-q", "-m", "a run")
        self.push()
        self.assertNotIn("proof         out/fake  ", self.start("7", "--repo", self.repo))

    def test_the_first_screen_names_them(self) -> None:
        self.pull["body"] += "\n\n[Recorded proof](https://x.dev/run/index.html)"
        self.commit("add a proof", {"docs/proof/summary.md": "# Proof run, now\n\nProved 2 of 2 flows against local (x), commit abcdef1.\n", "docs/proof/index.html": "<title>Proof run</title>"})
        self.push()
        self.proof("run", self.git("rev-parse", "--short", "HEAD"))
        self.proof("other", "1234567")
        said = self.start("7", "--repo", self.repo)
        self.assertIn("proof         out/run", said)
        self.assertNotIn("out/other", said)
        rows = '<table data-tier="skip"><tr data-file="docs/proof/*"><td>A recording.</td></tr></table>'
        text = filled().replace('<section id="files">', f'<section id="files">{rows}')
        self.finish(text)
        screen = re.search(r"<dt>Recorded proof</dt><dd>(.*?)</dd>", self.page()).group(1)
        self.assertIn('href="https://x.dev/run/index.html"', screen)
        self.assertRegex(screen, r'href="https://github\.com/acme/api/blob/\w+/docs/proof/summary\.md"[^>]*>docs/proof/summary\.md</a>, 2 of 2 flows proved at commit abcdef1')
        self.assertIn('data-proof="out/run"', screen)
        self.assertNotIn("file:", screen)

        done = self.run_tool("share.py", self.guide, "--yes")
        self.assertEqual(done.returncode, 0, done.stderr)
        copied = (self.guides / "to-send" / "review-guide-api-7.html").read_text(encoding="utf-8")
        self.assertNotIn("out/run", copied)
        self.assertIn("docs/proof/summary.md", copied)

    def test_a_proof_opens_in_the_editor(self) -> None:
        place = self.proof("run", self.git("rev-parse", "--short", "HEAD"))
        self.start("7", "--repo", self.repo)
        self.finish(filled())
        page = self.page()
        self.assertEqual(open_proof(page, "out/run", "acme/api")[0], "refused")  # No editor is known.
        page = page.replace('"editor":""', '"editor":"cursor"')
        self.assertEqual(open_proof(page, "out/run", "acme/api"), ("follow", f"cursor://file{place}/summary.md"))
        self.assertEqual(open_proof(page, "../..", "acme/api")[0], "refused")
        (place / "summary.md").unlink()
        self.assertIn("any more", open_proof(page, "out/run", "acme/api")[1])

    def test_a_copy_says_nothing_of_a_proof_on_this_computer(self) -> None:
        self.proof("run", self.git("rev-parse", "--short", "HEAD"), "apps/web/out")
        self.start("7", "--repo", self.repo)
        self.finish(filled())
        self.assertIn("Recorded proof", self.page())
        self.run_tool("share.py", self.guide, "--yes")
        copied = (self.guides / "to-send" / "review-guide-api-7.html").read_text(encoding="utf-8")
        self.assertNotIn("Recorded proof", review_in(copied))


class Folders(ToolCase):
    """A person can say where their guides are."""

    def test_the_usual_ones(self) -> None:
        reviews = self.home / "Developer" / "tickets" / "DEV-1" / "reviews"
        reviews.mkdir(parents=True)
        self.assertEqual(guides.default_roots(), [self.guides, reviews])
        self.assertEqual(guides.ticket_of(reviews / "guide.html"), "DEV-1")
        self.assertEqual(guides.ticket_of(self.guides / "guide.html"), "")

    def test_their_own(self) -> None:
        places = [self.home / "w [x]" / name / "docs" for name in ("A-1", "B-2")]
        for place in [*places, self.home / "all"]:
            place.mkdir(parents=True)
        file = guides.folders_file()
        file.parent.mkdir(parents=True)
        file.write_text("# mine\n~/w [x]/*/docs/\n\n~/all\nnot a path\n", encoding="utf-8")
        self.assertEqual(guides.default_roots(), [*places, self.home / "all"])
        self.assertEqual(guides.new_guides_folder(), self.home / "all")
        self.assertEqual(guides.ticket_of(places[1] / "guide.html"), "B-2")
        done = self.run_tool("find.py", "--repo", "a/b", "--pr", "1")
        self.assertEqual(done.stdout, f"write  {self.home}/all/guide-b-1.html\n")


    def test_only_folders_of_tickets(self) -> None:
        file = guides.folders_file()
        file.parent.mkdir(parents=True)
        file.write_text('\ufeff"~/work/*/reviews" # mine\n', encoding="utf-8")
        self.assertEqual(guides.usual_places(), ["~/work/*/reviews"])
        self.assertEqual(guides.default_roots(), [guides.new_guides_folder()])

    def test_a_ticket_behind_a_link(self) -> None:
        place = self.home / "real" / "A-1" / "reviews"
        place.mkdir(parents=True)
        (self.home / "box").symlink_to(self.home / "real")
        file = guides.folders_file()
        file.parent.mkdir(parents=True)
        file.write_text("~/box/*/reviews\n", encoding="utf-8")
        self.assertEqual(guides.ticket_of((place / "guide.html").resolve()), "A-1")


class Changed(PullCase):
    """What a second start says when somebody only looks again."""

    def test_nothing_changed_writes_no_version(self) -> None:
        self.write()
        os.utime(self.guide, (1_000_000_000, 1_000_000_000))
        self.assertIn("NOTHING CHANGED", self.start("7", "--repo", self.repo))
        self.assertEqual(self.guide.stat().st_mtime, 1_000_000_000)
        self.assertEqual(list(self.guides.glob("*.bak")), [])

    def test_a_guide_in_a_folder_that_is_not_named_any_more(self) -> None:
        self.write()
        file = guides.folders_file()
        file.parent.mkdir(parents=True)
        file.write_text("~/mine\n", encoding="utf-8")
        self.assertIn(f"OLD GUIDE of the same pull request in a folder that folders.txt does not name: {self.guide}.", self.start("7", "--repo", self.repo))

    def test_an_address_of_another_place(self) -> None:
        done = self.run_tool("start.py", "https://gitlab.com/a/b/-/merge_requests/3")
        self.assertEqual(done.returncode, 3)
        self.assertIn("not the address of a pull request on github.com", done.stdout)


class Sample(unittest.TestCase):
    def test_the_sample_guide_is_in_the_design_of_now(self) -> None:
        page = sample_page.SAMPLE.read_text(encoding="utf-8")
        self.assertTrue(page == sample_page.now(page), "run tests/sample_page.py")
