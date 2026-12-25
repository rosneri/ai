import json
import os
import unittest

from lab import PullCase, filled
from sample import guide

import catalog
import reader
import record
from test_serve import ListCase


class Rows(PullCase):
    """What the list says about a guide."""

    def setUp(self) -> None:
        super().setUp()
        self.write()

    def row(self) -> dict:
        return catalog.rows_of([self.guide])[0]

    def save(self, *steps: dict) -> None:
        reader.save(reader.file_for(self.guide, self.page()), list(steps))

    def test_what_helps_to_choose(self) -> None:
        row = self.row()
        self.assertEqual((row["repo"], row["pull"], row["pr_state"], row["risk"]), ("acme/api", 7, "Open", "high"))
        self.assertEqual(row["size"], [2, 7, 2])  # Without the lockfile.
        self.assertEqual(row["commit"], self.pull["head"]["sha"][:7])
        self.assertEqual((row["progress"]["read"], row["progress"]["risks"], row["progress"]["begun"]), (0, 3, False))

    def test_progress_follows_the_reader(self) -> None:
        items = record.read(self.page())["items"]
        lock = {"matters-lock": items["matters-lock"]["hash"]}
        self.save({"do": "read", "items": lock}, {"do": "close", "items": lock}, {"do": "ask", "question": {"id": "1", "question": "Why?"}})
        progress = self.row()["progress"]
        self.assertEqual((progress["read"], progress["risks"], progress["questions"]), (1, 2, 1))
        self.assertIn("1 open question", catalog.as_markdown([self.row()], "http://x/"))

    def test_all_can_be_read_and_closed(self) -> None:
        items = record.read(self.page())["items"]
        marks = {name: item["hash"] for name, item in items.items() if name not in ("start", "data", "api", "suggestions", "rcomments")}
        self.save({"do": "read", "items": marks}, {"do": "close", "items": marks})
        progress = self.row()["progress"]
        self.assertEqual((progress["read"], progress["risks"], progress["news"]), (progress["parts"], 0, 0))

    def test_only_risks_that_can_be_closed_count(self) -> None:
        article = '<article data-risk="high" data-how="guess" data-tests="not needed: a text"><h4>Another one</h4></article>'
        self.start(*("7", "--repo", self.repo, "--scratch"))
        self.finish(filled(more=f'<section id="suggestions">{article}</section><section id="more" data-title="More">{article}</section>'))
        self.assertEqual(self.row()["progress"]["risks"], 3)

    def test_a_settled_risk_is_not_the_highest(self) -> None:
        page = self.page().replace('"risk":"high"', '"risk":"low"')
        self.guide.write_text(page, encoding="utf-8")
        self.assertEqual(self.row()["risk"], "medium")  # Whatever the code in the guide looks like.

    def test_a_hidden_guide_comes_back_with_news(self) -> None:
        catalog.hide(self.guide, True)
        self.assertTrue(self.row()["hidden"])
        self.assertIn("NOTHING CHANGED", self.start())
        self.assertTrue(self.row()["hidden"])
        self.commit("limit the wait", {"src/transfer.service.ts": "export const a = 1;\n"})
        self.push()
        self.start()
        self.finish(code=1)  # Not complete is new too.
        self.assertFalse(self.row()["hidden"])
        catalog.hide(self.guide, True)
        catalog.hide(self.guide, False)
        self.assertFalse(self.row()["hidden"])

    def test_a_refresh_does_not_change_the_order(self) -> None:
        old = self.guide.with_name("old.html")
        old.write_text(guide(), encoding="utf-8")
        os.utime(old, (1000, 1000))
        self.run_tool("refresh.py", old)
        rows = catalog.rows_of([old, self.guide])
        self.assertEqual([row["file"] for row in rows], [self.guide.name, "old.html"])
        self.assertEqual((rows[1]["size"], rows[1]["progress"], rows[1]["risk"]), (None, None, "high"))


class Groups(ListCase):
    def test_guides_of_a_ticket_stay_together(self) -> None:
        folder = self.home / "Developer" / "tickets" / "DEV-1" / "reviews"
        for at, (name, pull, where) in enumerate(
            [("a.html", 1, folder), ("b.html", 2, self.guide.parent), ("c.html", 3, folder), ("old.html", 1, folder)]
        ):
            page = self.page(name, guide().replace('data-pr="3318"', f'data-pr="{pull}"'), where)
            os.utime(page, (9000 - at, 9000 - at))
        self.guide.unlink()
        self.start()
        groups = json.loads(self.get(f"http://127.0.0.1:{self.port}/api/reviews"))["groups"]
        shown = [(one["ticket"], [[b["current"]["pull"], len(b["revisions"])] for b in one["bundles"]]) for one in groups]
        self.assertEqual(shown, [("DEV-1", [[1, 1], [3, 0]]), ("", [[2, 0]])])


if __name__ == "__main__":
    unittest.main()
