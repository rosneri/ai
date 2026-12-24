import os
import subprocess
import unittest
from pathlib import Path

from case import ToolCase

LINES = [f"line {number}" for number in range(1, 41)]


class Changes(ToolCase):
    """A rerun must read what changed in the pull request, and nobody else's work."""

    def setUp(self) -> None:
        super().setUp()
        self.repo = self.home / "repo"
        self.repo.mkdir()
        os.environ.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.com",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.com",
        )
        self.git("init", "-q", "-b", "main")
        self.commit(**{"app.txt": LINES, "other.txt": ["other"]})
        self.git("switch", "-q", "-c", "pr")
        self.old = self.commit(**{"app.txt": self.with_line(5, "the PR's line")})

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    def commit(self, **files: "list[str] | None") -> str:
        for name, lines in files.items():
            path = Path(self.repo, name)
            path.unlink() if lines is None else path.write_text("\n".join(lines) + "\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def with_line(self, number: int, text: str, lines: "list[str]" = LINES) -> "list[str]":
        return [*lines[: number - 1], text, *lines[number:]]

    def main_moves(self, **files: "list[str]") -> None:
        self.git("switch", "-q", "main")
        self.commit(**files)
        self.git("switch", "-q", "pr")

    def answer(self, old: str = "", base: str = "main") -> "tuple[str, dict[str, str]]":
        done = self.run_tool("changes.py", "--repo", self.repo, "--base", base, "--old", old or self.old)
        first, *rest = done.stdout.splitlines()
        self.assertEqual(done.returncode, 3 if first == "cannot tell" else 0, done.stderr)
        rows = [line.split(maxsplit=1) for line in rest if first == "changed" and not line.startswith(" ")]
        return first, {name: state for state, name in rows}

    def test_no_new_commit(self) -> None:
        self.assertEqual(self.answer(), ("same", {}))

    def test_a_new_commit(self) -> None:
        self.commit(**{"new.txt": ["new"]})
        self.assertEqual(self.answer(), ("changed", {"new.txt": "new"}))

    def test_the_printed_command_works_from_any_folder(self) -> None:
        folder = self.repo / "it's here"
        folder.mkdir()
        self.commit(**{"it's here/new.txt": ["a new line"]})
        done = self.run_tool("changes.py", "--repo", folder, "--base", "main", "--old", self.old)
        command = done.stdout.splitlines()[-1].strip()
        shown = subprocess.run(command, shell=True, cwd=self.home, capture_output=True, text=True)
        self.assertIn("+a new line", shown.stdout, shown.stderr)

    def test_merging_main_is_not_a_change(self) -> None:
        self.main_moves(**{"other.txt": ["someone else's work"], "added.txt": ["more of it"]})
        self.git("merge", "-q", "--no-edit", "main")
        self.assertEqual(self.answer(), ("same", {}))

    def test_merging_main_hides_no_own_change(self) -> None:
        self.main_moves(**{"other.txt": ["someone else's work"]})
        self.git("merge", "-q", "--no-edit", "main")
        self.commit(**{"app.txt": self.with_line(5, "a better line")})
        self.assertEqual(self.answer(), ("changed", {"app.txt": "changed"}))

    def test_a_rebase_is_not_a_change(self) -> None:
        self.main_moves(**{"app.txt": ["a new first line", *LINES]})
        self.git("rebase", "-q", "main")
        self.assertEqual(self.answer(), ("same", {}))

    def test_an_amended_commit(self) -> None:
        self.git("reset", "-q", "--soft", "main")
        self.commit(**{"app.txt": self.with_line(9, "another line")})
        self.assertEqual(self.answer(), ("changed", {"app.txt": "changed"}))

    def test_a_change_taken_back(self) -> None:
        self.commit(**{"app.txt": LINES})
        self.assertEqual(self.answer(), ("changed", {"app.txt": "gone"}))

    def test_moved_code_is_a_change(self) -> None:
        moved = [*LINES[5:20], "the PR's line", *LINES[20:]]
        self.commit(**{"app.txt": moved})
        self.assertEqual(self.answer(), ("changed", {"app.txt": "changed"}))

    def test_a_fixed_conflict_is_told_apart(self) -> None:
        self.main_moves(**{"app.txt": self.with_line(6, "main's line")})
        subprocess.run(["git", "-C", self.repo, "merge", "-q", "main"], capture_output=True)
        self.commit(**{"app.txt": self.with_line(6, "main's line", self.with_line(5, "the PR's line"))})
        self.assertEqual(self.answer(), ("changed", {"app.txt": "resolved"}))

    def test_a_missing_old_commit(self) -> None:
        self.assertEqual(self.answer(old="0123456789012345678901234567890123456789")[0], "cannot tell")

    def test_a_merged_pull_request(self) -> None:
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--ff-only", "pr")
        self.git("switch", "-q", "pr")
        self.commit(**{"new.txt": ["new"]})
        self.assertEqual(self.answer()[0], "cannot tell")

    def test_an_unknown_target_branch(self) -> None:
        self.commit(**{"new.txt": ["new"]})
        self.assertEqual(self.answer(base="nope")[0], "cannot tell")

    def test_a_ref_that_looks_like_an_option(self) -> None:
        self.commit(**{"new.txt": ["new"]})
        done = self.run_tool("changes.py", "--repo", self.repo, "--base=--output=x", "--old", self.old)
        self.assertEqual(done.returncode, 3)

    def test_names_with_spaces(self) -> None:
        self.commit(**{"a file [1].txt": ["new"]})
        self.assertEqual(self.answer(), ("changed", {"a file [1].txt": "new"}))


if __name__ == "__main__":
    unittest.main()
