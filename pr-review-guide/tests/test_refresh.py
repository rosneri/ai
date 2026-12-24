import os
import re
import unittest
from pathlib import Path

from case import ToolCase
from sample import DIFF, guide


def old_design(html: str) -> str:
    """The guide as an earlier template would have made it."""
    return html.replace("</style>", "/* earlier design */</style>", 1)


def main_of(html: str) -> str:
    return re.search(r"<main\b.*</main>", html, re.S).group(0)


class Refresh(ToolCase):
    def test_keeps_the_review_and_changes_the_design(self) -> None:
        before = old_design(guide())
        path = self.page("guide-api-1.html", before)
        done = self.run_tool("refresh.py", path)
        after = path.read_text(encoding="utf-8")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertNotIn("earlier design", after)
        self.assertEqual(main_of(after), main_of(before))

    def test_backslashes_in_code_survive(self) -> None:
        for number, code in enumerate([DIFF, r"+ '\d'", r"+ \1 \g<1> \g<name>", "+ a\\", r"+ '\u00e9\x41\N{DASH}'"]):
            with self.subTest(code=code):
                before = old_design(guide(diff=code))
                path = self.page(f"guide-api-{number}.html", before)
                self.assertEqual(self.run_tool("refresh.py", path).returncode, 0)
                self.assertEqual(main_of(path.read_text(encoding="utf-8")), main_of(before))

    def test_a_title_with_backslashes_survives(self) -> None:
        path = self.page("guide-api-1.html", old_design(guide(title=r"Match \d+ and \1")))
        self.assertEqual(self.run_tool("refresh.py", path).returncode, 0)
        self.assertIn(r"Match \d+ and \1", re.search("<title>.*?</title>", path.read_text(), re.S).group(0))

    def test_line_endings_and_other_languages_survive(self) -> None:
        before = old_design(guide(title="שלום 你好", diff="+ a\r\n+ b\r\n"))
        path = self.guides / "guide-api-1.html"
        path.write_bytes(before.encode("utf-8"))
        self.assertEqual(self.run_tool("refresh.py", path).returncode, 0)
        self.assertEqual(main_of(path.read_bytes().decode("utf-8")), main_of(before))

    def test_the_date_of_the_guide_stays(self) -> None:
        path = self.page("guide-api-1.html", old_design(guide()))
        os.utime(path, (1_000_000_000, 1_000_000_000))
        self.run_tool("refresh.py", path)
        self.assertEqual(path.stat().st_mtime, 1_000_000_000)

    def test_a_second_refresh_changes_nothing(self) -> None:
        path = self.page("guide-api-1.html", old_design(guide()))
        self.run_tool("refresh.py", path)
        once = path.read_bytes()
        self.assertIn("1 already current", self.run_tool("refresh.py", path).stdout)
        self.assertEqual(path.read_bytes(), once)
        self.assertEqual(len(list(self.guides.glob("*.bak"))), 1)

    def test_one_bad_guide_does_not_stop_the_others(self) -> None:
        self.page("a-bytes.html", "")
        (self.guides / "a-bytes.html").write_bytes(b"<main><details>\xff\xfe</details></main>")
        unescaped = guide().replace("Reissue cards", "Reissue <main> cards", 3)
        self.page("b-unescaped.html", unescaped)
        good = self.page("c-good.html", old_design(guide()))
        done = self.run_tool("refresh.py")
        self.assertEqual(done.returncode, 1)
        self.assertIn("1 updated, 0 already current, 0 skipped, 2 failed", done.stdout)
        self.assertNotIn("earlier design", good.read_text(encoding="utf-8"))
        self.assertEqual((self.guides / "b-unescaped.html").read_text(encoding="utf-8"), unescaped)

    def test_other_pages_and_saved_versions_are_left_alone(self) -> None:
        notes = self.page("notes.html", "<h1>Notes</h1>")
        self.page("guide-api-1.html", old_design(guide()))
        saved = self.page("guide-api-1.html.bak", "an earlier version")
        done = self.run_tool("refresh.py", self.guides, saved)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(notes.read_text(), "<h1>Notes</h1>")
        self.assertEqual(saved.read_text(), "an earlier version")
        self.assertIn("earlier design", (self.guides / "guide-api-1.html.2.bak").read_text())

    def test_a_missing_path_is_a_failure(self) -> None:
        done = self.run_tool("refresh.py", self.guides / "nothing.html")
        self.assertEqual(done.returncode, 1)
        self.assertIn("no such file", done.stderr)

    def test_dry_run_writes_nothing(self) -> None:
        self.page("guide-api-1.html", old_design(guide()))
        done = self.run_tool("refresh.py", "--dry-run")
        self.assertIn("1 to update", done.stdout)
        self.assertEqual([p.name for p in self.guides.iterdir()], ["guide-api-1.html"])
        self.assertFalse(self.state.exists())

    def test_the_first_change_makes_one_full_copy(self) -> None:
        ticket = self.home / "Developer" / "tickets" / "DEV-1" / "reviews"
        first = self.page("guide-api-1.html", old_design(guide()))
        self.page("guide-api-1.html.bak", "an earlier version")
        self.page("guide.html", old_design(guide()), ticket)
        done = self.run_tool("refresh.py", first)
        self.assertIn("One full copy", done.stderr)
        place = self.state / "first-copy"
        copies = {p.name for p in place.rglob("*") if p.is_file() and p.name != ".complete"}
        self.assertEqual(copies, {"guide-api-1.html", "guide-api-1.html.bak", "guide.html"})
        copy = place / Path(first).relative_to("/")
        self.assertIn("earlier design", copy.read_text(encoding="utf-8"))
        self.assertNotIn("One full copy", self.run_tool("refresh.py").stderr)
        self.assertIn("earlier design", copy.read_text(encoding="utf-8"))


class Versions(ToolCase):
    def test_every_version_stays_and_can_come_back(self) -> None:
        path = self.page("guide-api-1.html", guide(title="one"))
        for title in ("two", "three"):
            self.assertEqual(self.run_tool("versions.py", "keep", path).returncode, 0)
            path.write_text(guide(title=title), encoding="utf-8")
        self.assertEqual(len(self.run_tool("versions.py", "list", path).stdout.splitlines()), 2)
        self.assertEqual(self.run_tool("versions.py", "restore", path, 1).returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), guide(title="one"))
        self.assertEqual((self.guides / "guide-api-1.html.3.bak").read_text(encoding="utf-8"), guide(title="three"))

    def test_keeping_twice_saves_once(self) -> None:
        path = self.page("guide-api-1.html", guide())
        self.run_tool("versions.py", "keep", path)
        self.run_tool("versions.py", "keep", path)
        self.assertEqual(len(list(self.guides.glob("*.bak"))), 1)

    def test_an_unknown_version_changes_nothing(self) -> None:
        path = self.page("guide-api-1.html", guide())
        self.assertNotEqual(self.run_tool("versions.py", "restore", path, 7).returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), guide())


if __name__ == "__main__":
    unittest.main()
