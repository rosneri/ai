import os
import re
import unittest
from pathlib import Path

from case import ToolCase
from sample import SHA, guide

from guides import TEMPLATE, tool_version  # noqa: E402  (sample puts the skill on the path)
from identity import identity_of  # noqa: E402


def about(repo: str, number: object = "", branch: str = "", title: str = "Some work") -> str:
    """A guide that records its pull request, as this version writes it."""
    page = guide(title=title)
    for name, value in {"repo": repo, "pr": number, "branch": branch}.items():
        page = re.sub(rf'(<main\b[^>]*data-{name}=")[^"]*', lambda found, v=value: f"{found.group(1)}{v}", page, count=1)
    return page


def unmarked(header: str) -> str:
    """A guide from before 0.3.0, which has only its header."""
    page = re.sub(r"<main\b[^>]*>", "<main>", guide())
    return re.sub(r'<div class="meta">.*?</div>', f'<div class="meta">{header}</div>', page, count=1, flags=re.S)


class IdentityOf(unittest.TestCase):
    def test_the_record(self) -> None:
        found = identity_of(guide())
        self.assertEqual((found.repo, found.pull, found.head, found.key), ("acme/api", 3318, SHA, "acme/api#3318"))
        self.assertEqual(identity_of(about("acme/api", "", "fix/a")).key, "acme/api@fix/a")

    def test_headers_of_older_guides(self) -> None:
        link = '<a href="https://github.com/acme/api/pull/7">'
        for header, key in {
            f"{link}#7</a> · main ← x · reviewed at {SHA}": "acme/api#7",
            f'<a class="x" href="https://github.com/acme/api/pull/7/files">PR</a> · reviewed at {SHA}': "acme/api#7",
            f"acme/api PR 7 (2 commits). Update · reviewed at {SHA}": "acme/api#7",
            f"acme/api, range 1..2 · see {link}#7</a> · reviewed at <code>{SHA}</code>": "",
            f"#7 · main ← x · reviewed at {SHA}": "",
            "no idea": "",
        }.items():
            with self.subTest(header=header):
                found = identity_of(unmarked(header))
                self.assertEqual(found.key, key)
                self.assertEqual(found.head, SHA if SHA in header else "")

    def test_the_template_shows_the_version_of_the_tool(self) -> None:
        self.assertIn(f'data-prg-version="{tool_version()}"', TEMPLATE.read_text(encoding="utf-8"))


class Find(ToolCase):
    def find(self, repo: str, number: object, *more: object) -> "list[tuple[str, str]]":
        done = self.run_tool("find.py", "--repo", repo, "--pr", number, *more)
        self.assertEqual(done.returncode, 0, done.stderr)
        return [(line.split()[0], Path(line.split()[1]).name) for line in done.stdout.splitlines()]

    def test_the_first_guide(self) -> None:
        self.assertEqual(self.find("acme/api", 7), [("write", "guide-api-7.html")])

    def test_the_same_number_in_two_repositories(self) -> None:
        self.page("pr-review-7.html", about("acme/web", 7))
        self.page("guide-api-7.html", about("other/api", 7))
        self.assertEqual(self.find("acme/api", 7), [("write", "guide-acme-api-7.html")])
        self.assertEqual(self.find("acme/web", 7)[0], ("guide", "pr-review-7.html"))
        self.page("guide-acme-api-7.html", about("acme/api", 71))
        self.assertEqual(self.find("acme/api", 7), [("write", "guide-acme-api-7-2.html")])

    def test_two_guides_of_one_pull_request(self) -> None:
        older = self.page("one.html", about("acme/api", 7))
        self.page("two.html", about("Acme/API", 7))
        os.utime(older, (1, 1))
        self.assertEqual(self.find("acme/api", 7)[:2], [("guide", "two.html"), ("older", "one.html")])

    def test_an_unclear_guide_is_a_question(self) -> None:
        self.page("pr-review-7.html", unmarked("#7 · main ← x"))
        self.page("pr-review-77.html", unmarked("#77 · main ← x"))
        self.assertEqual(self.find("acme/api", 7), [("ask", "pr-review-7.html"), ("write", "guide-api-7.html")])

    def test_ticket_folders_are_searched(self) -> None:
        folder = self.home / "Developer" / "tickets" / "DEV-1" / "reviews"
        self.page("guide.html", about("acme/api", 7), folder)
        self.assertEqual(self.find("acme/api", 7)[0], ("guide", "guide.html"))

    def test_a_branch(self) -> None:
        self.page("one.html", about("acme/api", "", "fix/a b"))
        done = self.run_tool("find.py", "--repo", "acme/api", "--branch", "fix/a b")
        self.assertIn("guide  ", done.stdout)
        self.assertIn("guide-api-fix-a-b.html", done.stdout)


if __name__ == "__main__":
    unittest.main()
