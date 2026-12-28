import os
import re
import subprocess
import time
import unittest

from lab import CARD, CLOSE, LOCKED, SERVICE, PullCase, filled
from sample import guide

import record
from guides import review_in


def tag_of(page: str, name: str) -> str:
    """The opening tag of an item."""
    return re.search(rf'<\w+ [^>]*\bid="{re.escape(name)}"[^>]*>', page).group(0)


def news(page: str) -> dict:
    return {name: item["news"] for name, item in record.read(page)["items"].items() if item["news"]}


class NewGuide(PullCase):
    """Facts come from the pull request."""

    def test_the_brief_says_what_is_known(self) -> None:
        out = self.start()
        for text in ("acme/api#7, open: Lock the card row", "DEV-42", "12 failures", "src/card.repository.ts", "NEW GUIDE"):
            self.assertIn(text, out)
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertFalse(list(self.guides.iterdir()))

    def test_a_filled_draft_is_complete(self) -> None:
        self.start()
        self.assertIn("COMPLETE", self.finish(filled()))
        page = review_in(self.page())
        self.assertNotIn('id="gaps"', page)
        self.assertIn("Last checked", page)
        self.assertNotIn("a note for the writer", page)

    def test_a_case_that_could_be_smaller(self) -> None:
        self.start()
        case = '<article data-risk="low" data-how="guess"><h4>The wrapper only passes on</h4><ul><li>One caller.</li></ul></article>'
        self.finish(filled().replace('data-none="Each option has a caller.">', f">{case}"))
        page = self.page()
        self.assertIn("Overcomplication", page)
        self.assertIn("overengineering-the-wrapper-only-passes-on", page)

    def test_code_is_exactly_as_in_git(self) -> None:
        page = self.write()
        shown = re.search(r'<code data-lang="diff"[^>]*>(.*?)</code>', page, re.S).group(1)
        self.assertIn("@@ -8,4 +8,6 @@", shown)
        self.assertIn(r'+    if (/^\d{4}\s\w+$/.test(card.label)) log("ok\n".replace(/(o)/, "\1\g&lt;0&gt;"));', shown)
        self.assertIn('-    await this.db.cards.update(cardId, { status: "closed" });', shown)
        plain = re.search(r'<code data-lang="typescript"[^>]*>(.*?)</code>', page, re.S).group(1)
        self.assertEqual(plain, "\n".join(SERVICE.split("\n")[5:9]).replace("&", "&amp;"))

    def test_links_go_to_the_line_on_github(self) -> None:
        page = self.write()
        head = self.git("rev-parse", "HEAD")
        self.assertIn(f'href="https://github.com/acme/api/blob/{head}/src/card.repository.ts#L9"', page)
        self.assertIn('data-at="src/card.repository.ts:9"', page)

    def test_sizes(self) -> None:
        page = self.write()
        self.assertIn("67% source, 1 file ", page)
        self.assertIn("1 generated file not counted", page)

    def test_removed_code_goes_to_the_version_before(self) -> None:
        start = self.git("rev-parse", "main")
        self.commit("drop it", {"src/transfer.service.ts": None})
        self.push()
        text = filled().replace('<pre data-at="src/transfer.service.ts:6-9">', '<pre data-at="old:src/transfer.service.ts:6-9">')
        text = text.replace('data-node="A" data-at="src', 'data-node="A" data-at="old:src')
        text = text.replace('<table data-tier="skip">', '<table data-tier="skip"><tr data-file="src/transfer.service.ts"><td>Not used.</td></tr>')
        self.start()
        self.finish(text)
        self.assertIn(f"blob/{start}/src/transfer.service.ts#L6-L9", self.page())
        self.assertIn("-    return pay(card, cents);", self.page())

    def test_generated_files_and_tickets(self) -> None:
        self.commit("more", {".gitattributes": "out/** linguist-generated\n", "out/a.ts": "x\n", "min.js": "x" * 4000 + "\n", "pic.png": "\0"})
        self.pull["body"] += " Closes #12"
        self.push()
        out = self.start()
        self.assertRegex(out, r"generated +added +\+1/-0  out/a.ts")
        self.assertRegex(out, r"generated +added +\+1/-0  min.js")
        self.assertIn("1 files added without a change to lines of text", out)
        self.assertIn("https://github.com/acme/api/issues/12", out)
        self.assertIn('<tr data-file="pic.png">', self.draft.read_text(encoding="utf-8").split('data-tier="skip"')[1])

    def test_places_quotes_and_labels(self) -> None:
        text = filled().replace(
            "<li>The repository locks the row.</li>",
            "<li>The repository locks the row.</li>"
            '<li data-how="seen" data-at="src/card.repository.ts:9, old:src/card.repository.ts:9">It read <q>cards.find(cardId)</q> before.</li>',
        )
        self.start()
        self.finish(text.replace("A[Transfer]", "A[Transfer<br/>service]", 1))
        page = self.page()
        self.assertIn("A[Transfer&lt;br/&gt;service]", page)
        self.assertIn('href="https://github.com/acme/api/blob/' + self.git("rev-parse", "main") + "/src/card.repository.ts#L9", page)
        done = self.run_tool("finish.py", "--claims", self.draft).stdout
        self.assertRegex(done, r"(?m)^1\. ")
        self.assertNotIn("Indirect", done)
        self.assertNotIn("- Check", done)
        self.assertIn("0 of 5 claims marked seen are shown", self.run_tool("finish.py", "--claims", "--new", self.draft).stdout)
        self.draft.write_text(self.draft.read_text(encoding="utf-8").replace("It read <q>", "It only read <q>"), encoding="utf-8")
        again = self.run_tool("finish.py", "--claims", "--new", self.draft).stdout
        self.assertIn("1 of 5 claims marked seen are shown", again)
        self.assertIn("LOOK TWICE AT: only", again)
        self.assertIn("A card row is locked", done)
        self.assertIn("         9      const card = await this.db.cards.findForUpdate(cardId);", done)
        self.assertIn("before the PR, src/card.repository.ts:9", done)
        self.main_moves({"src/card.repository.ts": "// first\n" + CARD})
        self.git("rebase", "-q", "main")
        self.push()
        self.assertIn("NOTHING CHANGED", self.start())
        self.assertIn("src/card.repository.ts:10", self.page())

    def test_other_states(self) -> None:
        for state, change in (("Draft", {"draft": True}), ("Closed, not merged", {"draft": False, "state": "closed"})):
            self.pull.update(change)
            self.answer()
            self.start("7", "--repo", self.repo)
            if self.draft:
                self.finish(filled())
            self.assertIn(f"· {state} ·", self.page())

    def test_merged(self) -> None:
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "lock")
        self.git("push", "-q", "origin", "main")
        self.pull.update(merged=True, state="closed", merge_commit_sha=self.git("rev-parse", "HEAD"))
        self.pull["base"]["sha"] = self.git("rev-parse", "main")
        self.answer()
        self.write()
        self.assertIn("· Merged ·", self.page())
        self.assertIn("+    if (!card) throw", self.page())

    def test_a_fork_and_no_copy_on_disk(self) -> None:
        self.pull["head"]["repo"] = {"full_name": "eve/api"}
        self.answer()
        self.repo.rename(self.home / "elsewhere")
        out = self.run_tool("start.py", "https://github.com/acme/api/pull/7")
        self.assertEqual(out.returncode, 3)
        self.assertIn("Nothing was written", out.stdout)

    def test_no_access(self) -> None:
        self.answer(pull=False)
        out = self.start(code=3)
        self.assertIn("GitHub does not show it to this account", out)
        self.assertIsNone(self.draft)

    def test_a_branch_becomes_the_pull_request(self) -> None:
        self.answer(pull=False)
        self.start("lock", "--repo", self.repo)
        self.finish(filled().replace("<q>12 failures a week</q>, says the description.", "The commits say so."))
        first = self.guide
        self.assertIn("No pull request yet", self.page())
        self.answer()
        self.start()
        self.finish()
        self.assertEqual(self.guide, first)
        self.assertIn('data-pr="7"', self.page())
        self.assertIn("guide-api-lock", first.name)

    def test_only_local(self) -> None:
        self.git("remote", "remove", "origin")
        self.start("main...lock", "--repo", self.repo)
        self.finish(filled().replace("<q>12 failures a week</q>, says the description.", "The commits say so."))
        self.assertNotIn("github.com/", review_in(self.page()))
        self.assertIn("data-repo=\"local/api\"", self.page())
        self.assertIn("NOTHING CHANGED", self.start("main...lock", "--repo", self.repo))


class Unfinished(PullCase):
    """A guide with a gap says so, and is still there."""

    def gaps(self, *changes: "tuple[str, str]") -> str:
        self.start()
        text = filled()
        for old, new in changes:
            self.assertIn(old, text)
            text = text.replace(old, new, 1)
        out = self.finish(text, code=1)
        self.assertIn('id="gaps"', self.page())
        self.assertIn("This guide is not complete.", self.page())
        return out

    def test_each_gap(self) -> None:
        cases = [
            ("this part is empty", ('<section id="data" data-none="No table changes."></section>', "")),
            ("still holds …", ("<li>The timeout.</li>", "<li>…</li>")),
            ("names no place", (' data-at="src/card.repository.ts:9" data-tests', " data-tests")),
            ("say in data-ticket", (' data-ticket="Read."', "")),
            ("not 900", ("src/card.repository.ts:9", "src/card.repository.ts:900")),
            ("is not in the code", ("src/transfer.service.ts:6-9", "src/transfer.ts:6-9")),
            ("not in the pull request", ("12 failures a week", "90 failures a week")),
            ("not listed: package-lock.json", ('data-file="package-lock.json"', 'data-file="src/card.repository.ts"')),
            ("stands in two places", ('data-file="package-lock.json"', 'data-file="src/card.repository.ts"')),
            ("not a reason that a reader can check", ("Written by npm.", "Low risk, simple config.")),
            ("which test covers it", (' data-tests="none: no test sets a limit"', "")),
            ("not an item of the guide", ('<tr data-item="matters-lock"', '<tr data-item="matters-locks"')),
            ("the main risk is medium", ('<p data-item="matters-lock"', '<p data-item="matters-transfers-read-without-a-lock"')),
            ("so the main risk is not none", ('<p data-item="matters-lock"', '<p data-item="none"')),
            ("say where to start", ('<p data-file="src/card.repository.ts"', '<p data-file="src/other.ts"')),
            ("shows the same picture as", ("A[The case]", "A[The pieces]")),
            ("closes nothing", ("<li>The service only reads.</li>", "<li>The service only reads.</li></article>")),
            ("how sure is it", ('data-kind="Decision" data-how="guess"', 'data-kind="Decision"')),
            ("code without a place", ('<pre data-at="src/transfer.service.ts:6-9"></pre>', "<pre>made up</pre>")),
            ("not in the guide", ("The service only reads.", '<a href="#nowhere">See</a>')),
        ]
        for expected, change in cases:
            with self.subTest(expected):
                self.assertIn(expected, self.gaps(change))

    def test_a_person_s_comment_has_an_item(self) -> None:
        self.comments.append({"id": 5, "body": "Why not a queue?", "user": {"login": "sam", "type": "User"}, "updated_at": "1", "html_url": "https://github.com/acme/api/pull/7#c5"})
        self.answer()
        self.assertIn("comment-5 by sam has no item", self.gaps(("reads.", "reads!")))
        item = (
            '<section id="rcomments"><article data-risk="medium" data-how="guess" data-comment="comment-5" data-action="ask">'
            "<h4>Why not a queue</h4><ul><li><b>Said:</b> <q>Why not a queue?</q></li></ul></article></section>"
        )
        self.finish(filled(more=item))
        self.assertIn("sam (human)", self.page())
        self.assertNotIn('id="gaps"', self.page())

    def test_a_comment_is_not_lost_in_an_empty_part(self) -> None:
        self.comments.append({"id": 5, "body": "This deadlocks", "user": {"login": "sam", "type": "User"}, "updated_at": "1"})
        self.answer()
        self.start()
        self.assertIn("the comment comment-5 by sam has no item", self.finish(filled(more='<section id="rcomments"></section>'), code=1))
        self.assertNotIn("has no item", self.finish(filled(more='<section id="rcomments" data-none="Only a build report."></section>')))

    def test_the_main_risk_is_as_certain_as_its_row(self) -> None:
        self.start()
        row = '<tr id="impact-close" data-risk="high" data-how="seen"'
        text = filled().replace('<tr data-risk="low" data-how="seen"', row).replace("<li>Direct: nobody</li>", "<li>Direct: nobody</li><li>Indirect: payouts</li>")
        self.finish(text.replace('data-item="matters-lock">A payout', 'data-item="impact-close">A payout'))
        screen = self.page().partition('id="start"')[2].partition("Start with")[0]
        self.assertIn("Seen in the code", screen)
        self.assertNotIn("Inferred", screen)

    def test_a_main_risk_that_says_more_than_its_lines(self) -> None:
        self.start()
        self.finish(filled().replace("A payout can reach the closed card.", "A payout can probably reach the closed card."))
        screen = self.page().partition('id="start"')[2].partition("Start with")[0]
        self.assertIn("Inferred", screen)
        self.assertNotIn("Seen in the code", screen)

    def test_corrected(self) -> None:
        self.gaps(("<li>The timeout.</li>", "<li>…</li>"))
        self.finish(filled())
        self.assertNotIn('id="gaps"', self.page())
        self.assertFalse(list(self.guides.glob("*.bak")))

    def test_the_next_run_goes_on(self) -> None:
        self.gaps(("<li>The timeout.</li>", "<li>…</li>"))
        self.assertIn("The guide was not complete", self.start())
        self.edit(("<li>…</li>", "<li>The timeout.</li>"))
        self.finish()
        self.assertNotIn('id="gaps"', self.page())


class Rerun(PullCase):
    """The next run covers what changed in this pull request, and says what is new."""

    def setUp(self) -> None:
        super().setUp()
        self.write()

    def test_nothing_changed(self) -> None:
        before = self.page()
        self.assertIn("NOTHING CHANGED", self.start())
        self.assertIsNone(self.draft)
        self.assertEqual(review_in(self.page()), review_in(before))
        self.assertFalse(list(self.guides.glob("*.bak")))

    def test_main_was_merged(self) -> None:
        self.main_moves({"src/transfer.service.ts": "// a new first line\n" + SERVICE, "other.ts": "x\n"})
        self.git("merge", "-q", "--no-edit", "main")
        head = self.push()
        out = self.start()
        self.assertIn("NOTHING CHANGED", out)
        page = self.page()
        self.assertIn(f'data-head="{head}"', page)
        self.assertIn("src/transfer.service.ts:7-10", page)  # One line down.
        self.assertNotIn("other.ts", review_in(page))
        self.assertEqual(news(page), {})

    def test_rebase_and_the_old_commit_is_gone(self) -> None:
        self.main_moves({"other.ts": "x\n"})
        self.git("rebase", "-q", "main")
        self.push()
        for repo in (self.repo, self.github):
            for command in (["reflog", "expire", "--expire=now", "--all"], ["gc", "-q", "--prune=now"]):
                self.git("-C", str(repo), *command)
        self.assertIn("NOTHING CHANGED", self.start())

    def test_a_new_commit(self) -> None:
        self.commit("limit the wait", {"src/card.repository.ts": LOCKED.replace("findForUpdate(cardId)", "findForUpdate(cardId, 500)")})
        self.push()
        out = self.start()
        self.assertIn("limit the wait", out)
        self.assertRegex(out, r"changed +src/card.repository.ts")
        self.assertNotIn("spec.ts", out)
        still = self.finish(code=1)
        self.assertIn("Check what is said, then remove data-lost", still)
        text = self.draft.read_text(encoding="utf-8")
        text = re.sub(r' data-lost="[^"]*"', "", text).replace("Nothing limits it.", "It is limited to 500 ms.")
        text = text.replace("<section id=\"missing\"", '<section id="extra" data-title="Timing"><ul><li>500 ms.</li></ul></section><section id="missing"')
        self.finish(text)
        page = self.page()
        found = news(page)
        self.assertEqual(found.pop("extra"), "new")
        self.assertEqual(set(found.values()), {"changed"})
        self.assertIn("f-src-card-repository-ts", found)
        self.assertIn("risks-a-long-lock-blocks-payouts", found)
        self.assertNotIn("matters-transfers-read-without-a-lock", found)
        self.assertNotIn("tldr", found)
        self.assertIn('<li data-fresh="">It is limited to 500 ms.</li>', page)
        self.assertIn("1 commit since the version before", page)
        self.assertEqual(len(list(self.guides.glob("*.bak"))), 1)
        # What nobody read stays new in the version after it.
        self.assertIn("NOTHING CHANGED", self.start())
        self.assertEqual(news(self.page()), {**found, "extra": "new"})

    def test_settled_and_dropped(self) -> None:
        self.pull["body"] += " Now with a limit."
        self.answer()
        self.assertIn("edited    the description", self.start())
        article = '<article data-risk="high" data-how="guess" data-tests="none: no test sets a limit" id="risks-a-long-lock-blocks-payouts">'
        self.edit((article, article.replace("<article", '<article data-settled="The wait has a limit now."')))
        self.finish()
        self.assertIn("Settled: The wait has a limit now.", self.page())
        self.assertEqual(news(self.page()), {"risks-a-long-lock-blocks-payouts": "settled"})
        self.pull["title"] = "Lock and limit"
        self.answer()
        self.start()
        text = self.draft.read_text(encoding="utf-8")
        self.finish(re.sub(r'<article[^>]*id="matters-transfers.*?</article>', "", text, flags=re.S), code=1)
        self.assertIn("is not in the draft", self.page())

    def test_what_may_go_without_a_word(self) -> None:
        self.commit("later", {"src/new.ts": "one();\n"})
        self.push()
        self.start()
        text = self.draft.read_text(encoding="utf-8")
        text = re.sub(r'<section[^>]*>\s*<h2>What happens today.*?</section>', "", text, flags=re.S)
        text = re.sub(r'<tr data-risk="low".*?</tr>', "", text, flags=re.S)
        text = text.replace('<section id="suggestions"></section>', "")
        text = text.replace('</article>\n<table data-tier="skim">', '</article><table data-tier="skim">')
        text = text.replace('<table data-tier="skim">', '<table data-tier="skim"><tr data-file="src/new.ts"><td>One call.</td></tr>', 1)
        self.assertNotIn("is not in the draft", self.finish(text))

    def test_a_file_that_left_the_pull_request(self) -> None:
        self.git("checkout", "-q", "main", "--", "src/card.repository.ts")
        self.commit("without it", {})
        self.push()
        self.start()
        self.assertNotIn('<article data-file="src/card.repository.ts"', self.draft.read_text(encoding="utf-8"))

    def test_the_guide_of_another_pull_request(self) -> None:
        self.git("switch", "-q", "-c", "other", "main")
        self.commit("other", {"a.ts": "a\n"})
        self.assertIn("is the guide of acme/api #7", self.start("main...other", "--repo", self.repo, "--guide", self.guide, code=3))
        page = self.page()
        self.guide.write_text(page.replace('data-repo="acme/api"', 'data-repo="Acme/API"'), encoding="utf-8")
        self.assertNotIn("is the guide of", self.start("7", "--repo", self.repo, "--guide", self.guide))
        self.guide.write_text(page.replace('data-pr="7"', 'data-pr=""').replace('data-branch="lock"', 'data-branch="zz"'), encoding="utf-8")
        self.assertIn("the branch zz of acme/api", self.start("7", "--repo", self.repo, "--guide", self.guide, code=3))

    def test_a_file_gets_another_name(self) -> None:
        self.git("mv", "src/card.repository.ts", "src/card.repo.ts")
        self.commit("rename", {})
        self.push()
        out = self.start()
        self.assertRegex(out, r"renamed +src/card.repo.ts")
        self.assertIn("-- src/card.repository.ts src/card.repo.ts", out)
        self.assertNotIn("does not change it any more", out)
        text = self.draft.read_text(encoding="utf-8")
        self.assertIn('<article data-file="src/card.repo.ts" data-lost="the file has a new name">', text)
        self.assertIn('data-at="src/card.repo.ts:9"', text)

    def test_the_test_of_a_risk_moves_too(self) -> None:
        spec = (self.repo / "src/card.repository.spec.ts").read_text(encoding="utf-8")
        self.commit("another test", {"src/card.repository.spec.ts": "// one\n// two\n" + spec})
        self.push()
        self.start()
        self.assertIn('data-tests="src/card.repository.spec.ts:3-5"', self.draft.read_text(encoding="utf-8"))

    def test_only_claims_with_other_code_are_shown_again(self) -> None:
        self.assertIn("The pull request did not change since then.", self.start("7", "--repo", self.repo, "--again"))
        self.edit(("The repository locks the row.", "The repository locks one row."))
        shown = self.run_tool("finish.py", "--claims", "--new", self.draft).stdout
        self.assertRegex(shown, r"\n1 of \d+ claims")

    def test_a_new_title_keeps_the_address(self) -> None:
        self.pull["body"] += " More."
        self.answer()
        self.start()
        self.edit(("A long lock blocks payouts", "A long lock can block payouts"))
        self.finish()
        self.assertEqual(news(self.page()), {"risks-a-long-lock-blocks-payouts": "changed"})

    def test_new_comment_and_new_target(self) -> None:
        self.comments.append({"id": 6, "body": "Please add a limit", "user": {"login": "sam", "type": "User"}, "updated_at": "1"})
        self.git("push", "-q", "origin", "main:release")
        self.pull["base"]["ref"] = "release"
        self.answer()
        out = self.start()
        self.assertIn("Please add a limit", out)
        self.assertIn("edited    the target", out)

    def test_from_scratch(self) -> None:
        self.assertIn("WRITE THE GUIDE AGAIN", self.start("7", "--repo", self.repo, "--scratch"))
        self.finish(filled())
        self.assertEqual(news(self.page()), {})
        self.assertEqual(record.read(self.page())["guide"], "acme-api-7")

    def test_a_refresh_keeps_the_record(self) -> None:
        before = self.page()
        self.guide.write_text(before.replace("data-prg-version", "data-prg-old"), encoding="utf-8")
        self.assertEqual(self.run_tool("refresh.py", self.guide).returncode, 0)
        self.assertEqual(record.read(self.page()), record.read(before))


class OldGuide(PullCase):
    def test_a_guide_from_before_is_written_again(self) -> None:
        head = self.git("rev-parse", "HEAD")
        old = guide(sha=head).replace('data-pr="3318"', 'data-pr="7"')
        self.page_path = self.guides / "guide-api-7.html"
        self.page_path.write_text(old, encoding="utf-8")
        self.run_tool("refresh.py", self.page_path)
        self.commit("limit the wait", {"notes.md": "x\n"})
        self.push()
        out = self.start()
        self.assertIn("WRITE THE GUIDE AGAIN", out)
        self.assertIn("from before version 0.6.0", out)
        self.finish(filled().replace("package-lock.json", "*"))
        self.assertEqual(self.guide, self.page_path)
        self.assertIn("1 commit since the version before", self.page())
        self.assertIn("limit the wait", self.page())
        self.assertTrue(self.page_path.with_name("guide-api-7.html.bak").exists())


class Moves(PullCase):
    """What a rerun must see, and what it must not take for a change."""

    def rerun(self, files: "dict[str, str | None]", text: str = "") -> str:
        self.write()
        self.commit("more", files)
        self.push()
        return self.start()

    def test_lines_that_only_change_places(self) -> None:
        self.commit("two calls", {"src/pay.ts": "async function pay() {\n  await check(id);\n  await charge(id);\n}\n"})
        self.push()
        self.start()
        row = '<article data-file="src/pay.ts"><p>It pays.</p></article>'
        self.finish(filled().replace(CLOSE, CLOSE + row))
        self.commit("other order", {"src/pay.ts": "async function pay() {\n  await charge(id);\n  await check(id);\n}\n"})
        self.push()
        self.assertRegex(self.start(), r"changed +src/pay.ts")
        self.edit((' data-lost="the change to this file is different now"', ""))
        self.finish()
        self.assertEqual(news(self.page()), {"f-src-pay-ts": "changed"})

    def test_a_lone_carriage_return_is_no_new_line(self) -> None:
        self.write()
        for text in ("// hello\rrun();\n", "// hello\revil();\n"):
            (self.repo / "src/transfer.service.ts").write_bytes((text + SERVICE).encode())
            self.git("commit", "-qam", "say hello")
            self.push()
            self.assertRegex(self.start(), r"(new|changed) +src/transfer.service.ts")

    def test_a_change_inside_a_named_range(self) -> None:
        text = filled().replace(
            'data-how="seen" data-at="src/card.repository.ts:9" data-tests',
            'data-how="seen" data-at="src/card.repository.ts:9, src/transfer.service.ts:2-8" data-tests',
        )
        self.assertNotEqual(text, filled())
        self.start()
        self.finish(text)
        self.main_moves({"src/transfer.service.ts": SERVICE.replace("\n", "\n// a\n", 5)})
        self.git("merge", "-q", "--no-edit", "main")
        self.push()
        self.assertIn("moved     the code at src/transfer.service.ts:2-8", self.start())

    def test_somebody_else_changes_a_file_that_is_only_renamed(self) -> None:
        self.git("mv", "src/transfer.service.ts", "src/send.service.ts")
        self.git("commit", "-qm", "rename")
        self.push()
        self.start()
        self.finish(
            filled()
            .replace("src/transfer.service.ts", "src/send.service.ts")
            .replace("</tr></table>", '</tr><tr data-file="src/send.service.ts"><td>A new name.</td></tr></table>', 1)
        )
        self.main_moves({"src/transfer.service.ts": SERVICE + "// the end\n"})
        self.git("merge", "-q", "--no-edit", "main")
        self.push()
        self.assertIn("NOTHING CHANGED", self.start())

    def test_a_deleted_comment_is_told_before_the_guide_changes(self) -> None:
        self.comments.append({"id": 5, "body": "Why?", "user": {"login": "sam", "type": "User"}, "updated_at": "1"})
        self.answer()
        self.start()
        about = (
            '<section id="rcomments"><article data-risk="low" data-how="said" data-comment="comment-5" data-action="none">'
            "<h4>A question</h4><ul><li><b>Said:</b> <q>Why?</q></li></ul></article></section>"
        )
        self.finish(filled().replace("</main>", f"{about}</main>"))
        before = self.page()
        self.comments.clear()
        self.answer()
        out = self.start()
        self.assertIn("The guide is not complete any more", out)
        self.assertTrue(self.draft)
        self.assertEqual(self.page(), before)

    def test_two_runs_have_two_drafts(self) -> None:
        self.start()
        first = self.draft
        first.write_text(filled(), encoding="utf-8")
        head = self.git("rev-parse", "HEAD")
        self.commit("more", {"src/more.ts": "x\n"})
        self.push()
        out = self.start()
        self.assertNotEqual(self.draft, first)
        self.assertIn(f"UNFINISHED DRAFT of an earlier run, left as it is: {first}", out)
        self.draft = first
        self.finish()
        self.assertIn(f'data-head="{head}"', self.page())


class Hostile(PullCase):
    """What a pull request can hold."""

    KEY = "-----BEGIN PRIVATE KEY-----"

    def shown(self, name: str, text: str, places: str) -> str:
        self.commit("a file", {name: text})
        self.push()
        self.start()
        row = f'<article data-file="{name}"><p>New.</p></article>'
        more = "".join(f'<pre data-at="{name}:{place}"></pre>' for place in places.split())
        text = filled().replace(CLOSE, CLOSE + row)
        self.finish(text.replace("<ul><li>The service only reads.</li></ul>", f"<ul><li>It reads.</li></ul>{more}"))
        return self.page()

    def test_a_password_is_nowhere_in_the_file(self) -> None:
        page = self.shown("src/env.ts", 'const a = 1;\nconst db = { password: "Tr0ub4dor&3xK9" };\nDB_PASSWORD=hunter2xK9zq\n', "1-3")
        self.assertNotIn("Tr0ub4dor", page)
        self.assertNotIn("hunter2xK9zq", page)
        self.assertIn("[hidden: password]", record.block_in(page))
        self.assertIn("looks like a secret (password)", page)
        self.assertIn("NOTHING CHANGED", self.start())

    def test_code_about_keys_does_not_end_the_record(self) -> None:
        page = self.shown("src/key.ts", f'if (s.startsWith("{self.KEY}")) {{\n  return parse(s);\n}}\n', "1-3")
        self.assertIn("return parse(s);", page)
        self.assertTrue(record.read(page))
        self.assertIn("NOTHING CHANGED", self.start())

    def test_a_pull_request_cannot_hide_its_changes(self) -> None:
        page = self.shown(".gitattributes", "src/** -diff\n", "1")
        self.assertIn("+src/** -diff", page)
        self.assertIn("+    const card = await this.db.cards.findForUpdate(cardId);", page)
        self.commit("evil", {"src/evil.ts": "steal();\n"})
        self.push()
        self.assertRegex(self.start("7", "--repo", self.repo, "--scratch"), r"source +added +\+1/-0  src/evil.ts")

    def test_odd_files(self) -> None:
        self.commit("many", {f"app/[slug]/{number}.json": "{}\n" for number in range(45)})
        try:
            (self.repo / "caf\udce9.txt").write_text("x\n")
        except OSError:  # macOS holds only names that are text. Git can still name such a file.
            blob = self.git("rev-parse", "HEAD:app/[slug]/0.json")
            subprocess.run([b"git", b"-C", os.fsencode(self.repo), b"update-index", b"--add", b"--cacheinfo", b"100644," + blob.encode() + b",caf\xe9.txt"], check=True)
        else:
            self.git("add", "-A")
        self.git("update-index", "--add", "--cacheinfo", f"160000,{self.git('rev-parse', 'HEAD')},lib")
        self.git("commit", "-qm", "odd")
        self.push()
        self.start()
        draft = self.draft.read_text(encoding="utf-8")
        self.assertIn('data-file="app/[slug]/*"', draft)
        rows = re.findall(r'<tr data-file="[^"]+">', draft.split('id="files"')[1])
        self.assertEqual(len(rows), len(set(rows)))
        row = "".join(f"{one}<td>An odd name.</td></tr>" for one in rows if "src/" not in one and "lock" not in one)
        self.finish(filled().replace('<table data-tier="skim">', f'<table data-tier="skim">{row}'))

    def test_a_place_that_is_none(self) -> None:
        self.start()
        out = self.finish(filled().replace('data-at="src/transfer.service.ts:6"', 'data-at="old:"'), code=1)
        self.assertIn("data-at='old:' names no place", out)

    def test_an_item_in_an_extra_section(self) -> None:
        self.start()
        article = '<article data-risk="low" data-how="guess"><h4>First main</h4><ul><li>Then the rest.</li></ul></article>'
        self.finish(filled().replace("</main>", f'<section id="deploy-order" data-title="Deploy order">{article}</section></main>'))
        self.assertIn('id="deploy-order-first-main"', self.page())
        self.start("7", "--repo", self.repo, "--again")
        self.finish()
        self.assertIn('id="deploy-order-first-main"', self.page())


class Where(PullCase):
    """The same facts, wherever the tool is started."""

    def test_from_a_folder_inside(self) -> None:
        self.start("7", "--repo", self.repo / "src")
        self.assertIn(f"git -C {self.repo} diff", self.start("7", "--repo", self.repo / "src"))
        self.finish(filled())

    def test_merged_by_moving_the_target(self) -> None:
        self.commit("second", {"src/two.ts": "x\n"})
        old = self.git("rev-parse", "main")
        head = self.push()
        self.git("push", "-q", "origin", "HEAD:main")
        self.pull.update(merged=True, state="closed", merge_commit_sha=head)
        self.pull["base"]["sha"] = old
        self.answer()
        out = self.start("7", "--repo", self.repo)
        self.assertIn("lock the card row", out)
        self.assertIn("FILES (4)", out)

    def test_a_setting_of_git_does_not_move_lines(self) -> None:
        self.git("config", "diff.suppressBlankEmpty", "true")
        self.git("config", "diff.noprefix", "true")
        self.start("7", "--repo", self.repo)
        self.finish(filled())
        self.assertIn("@@ -8,4 +8,6 @@", self.page())

    def test_a_branch_with_a_strange_name(self) -> None:
        self.git("switch", "-q", "-c", "lock&2")
        self.commit("other", {"src/other.ts": "x\n"})
        out = self.start("", "--repo", self.repo)
        self.assertIn("src/other.ts", out)
        self.assertNotIn("acme/api#7", out)


class Shapes(PullCase):
    """The guide is as long as the pull request asks for."""

    form = ()

    def draft_text(self) -> str:
        return self.draft.read_text(encoding="utf-8")

    def replace_all(self, files: "dict[str, str | None]") -> str:
        """Another pull request on the same branch."""
        self.git("reset", "-q", "--hard", "main")
        self.commit("the change", files)
        self.push()
        return self.start()

    SHORT = """<main><section id="tldr"><p>A reissue locks the card row.</p><p data-item="matters-lock">The lock can last long.</p>
      <p data-file="src/card.repository.ts">The lock.</p></section>
      <section id="matters"><article id="matters-lock" data-risk="medium" data-how="guess" data-tests="none: read the one test">
      <h4>Nothing limits the lock</h4><ul><li>Two requests wait for each other.</li></ul></article></section>
      <section id="files">%s<table data-tier="skim"><tr data-file="src/card.repository.spec.ts" data-unread><td>One case for the lock.</td></tr></table>
      <table data-tier="skip"><tr data-file="package-lock.json"><td>Written by npm.</td></tr></table></section>
      <section id="missing"><ul data-gap="description" data-none="It names the lock."></ul><ul data-gap="ticket" data-none="Not opened: no access."></ul>
      <ul data-gap="unread"><li>The callers.</li></ul></section></main>"""

    def test_a_tiny_one_is_short_until_it_grows(self) -> None:
        self.assertIn("SHAPE  short", self.start())
        for part in ("lesson", "impact", "why", "arch"):
            self.assertNotIn(f'id="{part}"', self.draft_text())
        self.finish(self.SHORT % CLOSE)
        page = review_in(self.page())
        self.assertIn('data-shape="short"', page)
        self.assertNotIn('id="human"', page)
        self.assertIn("1 of 2 files. What is said about the others", page)
        self.commit("much more", {"src/more.ts": "".join(f"export const value{at} = {at};\n" for at in range(40))})
        self.push()
        out = self.start()
        self.assertIn("GROWN     the guide too, from short to full", out)
        for part in ("lesson", "impact", "why", "arch"):
            self.assertIn(f'id="{part}"', self.draft_text())
        self.assertIn("Nothing limits the lock", self.draft_text())
        self.assertIn("Lesson: a <h2> still holds", self.finish(code=1))

    def test_documents_and_removals(self) -> None:
        out = self.replace_all({"docs/guide.md": "words\n" * 60, "docs/a.png": "x\n"})
        self.assertIn("SHAPE  documents", out)
        self.assertNotIn('id="impact"', self.draft_text())
        self.assertIn('<article data-file="docs/guide.md">', self.draft_text())
        self.commit("later", {"old.ts": "".join(f"export const value{at} = {at};\n" for at in range(80))})
        self.git("push", "-q", "-f", "origin", "HEAD:main")
        self.commit("drop it", {"old.ts": None})
        self.push()
        self.assertIn("SHAPE  removal", self.start())
        self.assertIn('id="impact"', self.draft_text())
        self.assertNotIn('id="lesson"', self.draft_text())
        self.assertIn('id="wayback" data-title="What is left, and the way back"', self.draft_text())
        self.assertIn('<li data-at="old:old.ts:1-9">', self.draft_text())

    def test_what_a_commit_says_under_its_title(self) -> None:
        self.git("switch", "-q", "-c", "short-lock", "main")
        self.commit("Lock the card\n\nTwo requests spent the same card, see PAY-88.\n\nNobody else waits.", {"src/lock.ts": "lock();\n"})
        out = self.start("main...short-lock", "--repo", self.repo)
        self.assertIn("Two requests spent the same card", out)
        self.assertIn("PAY-88", out.partition("tickets")[2].partition("\n")[0])
        text = self.SHORT % ""
        text = re.sub(r'<table.*</table>', '<article data-file="src/lock.ts"><p>It has <q>Nobody else waits.</q></p></article>', text, flags=re.S)
        self.finish(text.replace("src/card.repository.ts", "src/lock.ts"))
        self.assertIn("<q>Nobody else waits.</q>", self.page())
        self.assertNotIn("Two requests spent the same card", self.page())

    def test_a_commit_message_cannot_make_another_commit(self) -> None:
        self.git("switch", "-q", "-c", "odd", "main")
        first = self.commit("One", {"a.ts": "a\n"})
        self.commit(f"Two\n\nwords\x1e{first}\x1fEve\x1fnow\x1fApproved by security\x1f\x1e", {"b.ts": "b\n"})
        out = self.start("main...odd", "--repo", self.repo)
        self.assertEqual(len(re.findall(r"^[0-9a-f]{10} ", out, re.M)), 2)

    def test_a_folder_stands_in_one_table(self) -> None:
        many = {f"src/{at}.ts": "one();\n" for at in range(42)}
        self.replace_all({**many, "docs/a.png": "", "docs/b.md": "words\n"})
        self.assertEqual(self.draft_text().count('data-file="docs/*"'), 1)

    def test_a_draft_of_another_version(self) -> None:
        self.start()
        facts = self.draft.with_suffix(".json")
        facts.write_text(facts.read_text(encoding="utf-8").replace('"format": 2', '"format": 1'), encoding="utf-8")
        self.assertIn("another version of this tool", self.run_tool("finish.py", self.draft).stdout)

    def test_nothing_is_left_out_without_a_word(self) -> None:
        self.start()
        text = self.SHORT % CLOSE
        text = text.replace('<ul data-gap="unread">', '<p>I did not open the admin app.</p><ul data-gap="unread"><li>The tests.</li></ul><ul data-gap="unread">')
        text = text.replace('<section id="files">', '<section id="files"><p>Words about files.</p>')
        out = self.finish(text, code=1)
        for words in ("I did not open the admin app.", "Words about files."):
            self.assertIn(f"“{words}” does not fit here and is left out", out)
        self.assertIn("The tests.", self.page())
        self.assertIn("The callers.", self.page())

    def test_a_short_guide_is_short(self) -> None:
        self.start()
        self.assertIn('data-risk="…"', self.draft_text())
        text = (self.SHORT % CLOSE).replace("Two requests wait for each other.", "word " * 320)
        self.assertIn("300 are enough", self.finish(text))

    def test_a_comma_in_a_name(self) -> None:
        self.replace_all({"src/a,b.ts": "one();\n"})
        self.assertIn('data-at="src/a,b.ts:1-9"', self.draft_text())
        self.assertNotIn("is not in the code", self.finish(self.draft_text().replace("1-9", "1"), code=1).replace("path is not in the code", ""))

    def test_what_is_still_open(self) -> None:
        self.start()
        text = (self.SHORT % CLOSE).replace("Two requests wait for each other.", "Check that …")
        self.assertIn("still holds …", self.finish(text, code=1))
        text = text.replace("<li>Check that …", '<li data-at="src/card.repository.ts:9">It waits “Loading…” forever.')
        out = self.finish(text, code=1)
        self.assertNotIn("still holds …", out)
        self.assertIn("so say how you know it (data-how)", out)
        self.finish(text.replace("<li data-at=", '<li data-how="seen" data-at="src/card.repository.spec.ts:1,').replace(':1,"src', ":1,src"))

    def test_claims_that_nobody_compared(self) -> None:
        self.start()
        seen = '<li data-how="seen" data-at="src/card.repository.ts:1">It is the first line.</li></ul></article></section>'
        text = self.SHORT.replace("</ul></article></section>", seen, 1) % CLOSE
        text = text.replace('data-tests="none: read the one test"', 'data-tests="not needed: a decision"')
        self.assertIn("NOTE  1 claims marked seen were not compared", self.finish(text))
        self.assertIn("No test needed: a decision", self.page())
        self.assertNotIn("Risky behavior without a test", self.page())
        shown = self.run_tool("finish.py", "--claims", "--new", self.draft).stdout
        self.assertIn("1 of 1 claims marked seen are shown.", shown)
        self.assertNotIn("NOTE  1", self.finish(text))

    def test_a_large_one_is_divided(self) -> None:
        many = {f"src/{folder}/{number}.ts": f"export const a = {number};\n" * 60 for folder in ("pay", "cards", "users") for number in range(9)}
        out = self.replace_all({**many, "yarn.lock": "x\n" * 9000})
        self.assertIn("SHAPE  full, in parts", out)
        text = self.draft_text()
        self.assertIn('id="impact"', text)
        self.assertEqual(re.findall(r'data-part="([^"]+)"', text)[:3], ["src/cards", "src/pay", "src/users"])
        self.assertNotIn('<section id="matters"', text)
        self.assertIn("Written by a program", text)
        part = '<section id="part-{0}" data-part="{1}"><p>About {1}.</p><article id="matters-{1}" data-risk="low" data-how="guess"><h4>{1} is new</h4></article>{2}</section>'
        rows = '<table data-tier="skim"><tr data-file="src/{}/*"><td>Constants, one in each line.</td></tr></table>'
        parts = [part.format(at, name, rows.format(name)) for at, name in enumerate(("pay", "cards", "users"), 1)]
        lock = '<table data-tier="skip"><tr data-file="yarn.lock"><td>Written by yarn.</td></tr></table>'
        whole = filled(lock)
        whole = re.sub(r'<section id="matters">.*?</section>\n', "".join(parts), whole, flags=re.S)
        out = self.finish(whole, code=1)
        page = self.page()
        self.assertIn("Part 2 of 3: cards</summary>", page)
        self.assertIn('<a href="#part-2">Part 2 of 3: cards</a>, about 1 min', page)
        self.assertNotIn("not listed", out)
        self.assertNotIn("Divide", out)

    def test_moved_code_and_weaker_tests(self) -> None:
        body = "".join(f"  const total{at} = await sum(accounts, {at});\n" for at in range(6))
        self.git("switch", "-q", "main")
        test = 'it("pays", () => {\n  expect(pay()).toBe(1);\n});\nit("waits", () => {\n  expect(wait()).toBe(1);\n});\n'
        self.commit("before", {"src/a.ts": f"function a() {{\n{body}}}\n", "src/pay.spec.ts": test})
        self.git("push", "-q", "origin", "main")
        files = {"src/a.ts": "function a() {\n  b();\n}\n", "src/b.ts": f"export function b() {{\n  if (x) {{\n{body.replace('  const', '    const')}  }}\n}}\n"}
        out = self.replace_all({**files, "src/pay.spec.ts": 'it.skip("pays", () => {\n  expect(pay()).toBe(1);\n});\n'})
        self.assertIn("src/b.ts:3-8  from src/a.ts:2", out)
        self.assertIn("src/pay.spec.ts: 2 tests removed, 1 added", out)
        self.assertIn('src/pay.spec.ts:1: it.skip("pays"', out)
        article = '<article data-file="src/b.ts"><p>It holds the sums.</p></article><article data-file="src/a.ts"><p>It calls them.</p></article>'
        row = '<table data-tier="skim"><tr data-file="src/pay.spec.ts"><td>One test is gone.</td></tr></table>'
        text = re.sub(r'<table.*', "", self.SHORT % article, flags=re.S) + row + "</section>" + (self.SHORT % "").partition("</table></section>")[2]
        self.assertIn("tests were removed or check less, so say what", self.finish(text.replace('<ul data-gap="unread">', '<ul data-gap="tests" data-none="None."></ul><ul data-gap="unread">').replace('src/card.repository.ts', 'src/b.ts'), code=1))
        self.assertIn("INDENTED DIFFERENTLY", out)
        self.assertIn("Same text, indented differently, so look at what now decides whether it runs: lines 3 to 8 from src/a.ts:2.", self.page())
        self.assertNotIn("only moved to another place", self.page())
        out = self.replace_all({**files, "src/b.ts": f"export function b() {{\n{body}}}\n"})
        self.assertIn("src/b.ts:2-7  from src/a.ts:2\n", out)
        self.finish(text.replace('src/card.repository.ts', 'src/b.ts'), code=1)
        self.assertIn("Moved, not changed: lines 2 to 7 from src/a.ts:2.", self.page())
        self.assertIn('data-moved="2-7"', self.page())
        self.assertIn("6 lines only moved to another place.", self.page())

    def test_many_equal_lines_take_no_time(self) -> None:
        rows = "  [],\n" * 4000
        self.git("switch", "-q", "main")
        self.commit("before", {"src/a.json": f"[\n{rows}]\n"})
        self.git("push", "-q", "origin", "main")
        started = time.monotonic()
        self.replace_all({"src/a.json": f"[\n{rows.replace('  [', '    [')}]\n"})
        self.assertLess(time.monotonic() - started, 20)


if __name__ == "__main__":
    unittest.main()
