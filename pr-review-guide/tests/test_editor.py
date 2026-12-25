import os
import subprocess
import unittest
from pathlib import Path

from case import ToolCase
from sample import SKILL  # noqa: F401  (puts the skill on the path)

from editor import open_link  # noqa: E402


class Editor(ToolCase):
    """A link opens only in the user's own workspace, and only what the guide may point at."""

    def setUp(self) -> None:
        super().setUp()
        self.ticket = self.home / "Developer" / "tickets" / "DEV-1"
        self.repo = self.ticket / "api"
        self.file = self.page("a b.ts", "x", self.repo / "src")
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        subprocess.run(["git", "-C", self.repo, "remote", "add", "origin", "git@github.com:me/api.git"], check=True)
        self.workspace = self.page("DEV-1.code-workspace", "{}", self.ticket)
        self.calls = self.home / "calls.txt"
        cursor = self.page("cursor", f'#!/bin/sh\nprintf "%s|" "$@" > "{self.calls}"\n', self.home / "bin")
        cursor.chmod(0o755)
        os.environ["PATH"] = f"{cursor.parent}{os.pathsep}{os.environ['PATH']}"

    def open(self, path: "Path | str", repo: str = "acme/api") -> str:
        self.calls.unlink(missing_ok=True)
        answer, reason = open_link(f"cursor://file{str(path).replace(' ', '%20')}", repo)
        self.assertEqual(bool(reason), answer == "refused")
        self.assertEqual(self.calls.exists(), answer == "opened")
        return answer

    def test_opens_the_line_in_the_ticket_workspace(self) -> None:
        self.assertEqual(self.open(f"{self.file}:7"), "opened")
        self.assertEqual(self.calls.read_text(), f"{self.workspace}|--goto|{self.file}:7|")

    def test_opens_the_workspace_itself(self) -> None:
        self.assertEqual(self.open(self.workspace), "opened")
        self.assertEqual(self.calls.read_text(), f"{self.workspace}|")

    def test_a_workspace_from_the_pull_request_is_never_used(self) -> None:
        planted = [
            self.page("api.code-workspace", "{}", self.repo),
            self.page("src.code-workspace", "{}", self.repo / "src"),
        ]
        self.assertEqual(self.open(self.file), "opened")
        self.assertIn(str(self.workspace), self.calls.read_text())
        for workspace in planted:
            self.assertEqual(self.open(workspace), "refused")
        self.workspace.unlink()
        self.assertEqual(self.open(self.file), "follow")

    def test_a_link_out_of_the_clone_is_refused(self) -> None:
        self.assertEqual(self.open("/etc/hosts"), "refused")
        self.assertEqual(self.open(self.repo / "src" / "nothing.ts"), "refused")
        self.assertEqual(self.open(self.file, "acme/web"), "refused")
        (self.repo / "link.ts").symlink_to("/etc/hosts")
        self.assertEqual(self.open(self.repo / "link.ts"), "refused")

    def test_an_older_guide_that_names_no_repository(self) -> None:
        self.assertEqual(self.open(self.file, ""), "opened")
        self.workspace.unlink()
        self.assertEqual(self.open(self.file, ""), "refused")

    def test_a_home_folder_kept_in_git_is_fine(self) -> None:
        subprocess.run(["git", "init", "-q", self.home], check=True)
        self.assertEqual(self.open(self.file), "opened")

    def test_other_links(self) -> None:
        for link in ("https://example.com", "cursor://settings", "file:///etc/hosts", "", "cursor://file"):
            self.assertEqual(open_link(link, "acme/api")[0], "refused")


if __name__ == "__main__":
    unittest.main()
