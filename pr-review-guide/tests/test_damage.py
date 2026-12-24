import os
import re
import subprocess
import unittest
from pathlib import Path

import sample
from case import ToolCase

from damage import damaged  # noqa: E402  (sample puts the skill on the path)
from refresh import extract_main  # noqa: E402

BEFORE = ["const a = 1;", 'log("start\\n");', "const last = true;"]
AFTER = ["const a = 2;", 'log("one\\ttwo\\\\n");', 'if (/^\\d+$/.test(a)) log("x\\\\y");', "const last = true;"]


def refreshed_by_the_first_version(page: str) -> str:
    main = extract_main(page)
    return page.replace(main, damaged(main))


class Damage(ToolCase):
    def setUp(self) -> None:
        super().setUp()
        self.repo = self.home / "code" / "api"
        self.repo.mkdir(parents=True)
        # Without gh, so the check reads the clone the guide links to.
        tools = self.home / "bin"
        tools.mkdir()
        for tool in ("git", "ps"):
            found = subprocess.run(["which", tool], capture_output=True, text=True).stdout.strip()
            if found:
                (tools / tool).symlink_to(found)
        os.environ.update(
            PATH=str(tools),
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.com",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.com",
        )
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", "git@github.com:acme/api.git")
        self.write("src/card.repository.ts", BEFORE)
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        self.git("switch", "-q", "-c", "pr")
        self.head = self.write("src/card.repository.ts", AFTER)
        self.addCleanup(setattr, sample, "EDITOR", sample.EDITOR)
        sample.EDITOR = f"cursor://file{self.repo}/src"

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-C", str(self.repo), *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    def write(self, name: str, lines: "list[str]") -> str:
        path = self.repo / name
        path.parent.mkdir(exist_ok=True)
        path.write_text("\n".join(lines) + "\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def guide(self, *diff: str) -> str:
        lines = diff or ["@@ -1,3 +1,4 @@", *(f"-{line}" for line in BEFORE[:2]), *(f"+{line}" for line in AFTER[:3])]
        return sample.guide(diff="\n".join(lines), sha=self.head)

    def check(self, *args: object) -> "tuple[str, str]":
        done = self.run_tool("damage.py", *args)
        self.assertEqual(done.returncode, 0, done.stderr)
        return re.split(r"\s{2,}", done.stdout)[0], done.stdout

    def test_a_good_guide(self) -> None:
        self.page("guide-api-1.html", self.guide())
        self.assertEqual(self.check()[0], "fine")

    def test_a_damaged_guide_is_repaired_only_on_request(self) -> None:
        for times in (1, 2):
            with self.subTest(refreshes=times):
                good = broken = self.guide()
                for _ in range(times):
                    broken = refreshed_by_the_first_version(broken)
                self.assertNotEqual(good, broken)
                path = self.page(f"guide-api-{times}.html", broken)
                self.assertEqual(self.check(path)[0], "damaged")
                self.assertEqual(path.read_text(encoding="utf-8"), broken)
                self.assertEqual(self.check("--repair", path)[0], "repaired")
                self.assertEqual(path.read_text(encoding="utf-8"), good)
                self.assertEqual(Path(f"{path}.bak").read_text(encoding="utf-8"), broken)
                self.assertEqual(self.check(path)[0], "fine")

    def test_a_saved_version_repairs_text_and_diagrams_too(self) -> None:
        good = self.guide().replace("A[Transfer]", 'A["Transfer\\nmoney"]').replace("Support sees", "The \\t bug:")
        broken = refreshed_by_the_first_version(good)
        path = self.page("guide-api-1.html", broken)
        self.page("guide-api-1.html.bak", good)
        self.assertEqual(self.check("--repair", path)[0], "repaired")
        self.assertEqual(path.read_text(encoding="utf-8"), good)

    def test_code_from_nowhere_is_not_called_damage(self) -> None:
        self.page("guide-api-1.html", self.guide("+const a = 2;", "+const invented = 3;"))
        state, output = self.check()
        self.assertEqual(state, "cannot tell")
        self.assertIn("2 lines of code not found", output)

    def test_someone_elses_change_asks_for_a_rebuild(self) -> None:
        other = self.write("src/other.ts", ["export const other = 1;"])
        self.git("update-ref", "refs/remotes/origin/main", other)
        self.git("switch", "-q", "-c", "mine", "main")
        self.head = self.write("src/card.repository.ts", AFTER)
        self.git("update-ref", "refs/remotes/origin/main", "main")
        page = self.guide("+export const other = 1;").replace("src/card.repository.ts", "src/other.ts")
        self.page("guide-api-1.html", page)
        state, output = self.check()
        self.assertEqual(state, "rebuild", output)
        self.assertIn("src/other.ts", output)

    def test_a_guide_without_a_reachable_pull_request(self) -> None:
        sample.EDITOR = "cursor://file/nowhere/src"
        self.page("guide-api-1.html", self.guide())
        state, output = self.check()
        self.assertEqual(state, "cannot tell")
        self.assertIn("gh is not installed", output)

    def test_repair_needs_a_name(self) -> None:
        self.assertNotEqual(self.run_tool("damage.py", "--repair").returncode, 0)


if __name__ == "__main__":
    unittest.main()
