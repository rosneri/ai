"""A test case with its own home folder, so no test sees or changes real guides."""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from sample import SKILL


class ToolCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve() / "home"
        self.guides = self.home / "pr-review-guides"
        self.guides.mkdir(parents=True)
        self.state = self.home / ".local" / "state" / "pr-review-guide"
        before = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(before)))
        os.environ["HOME"] = str(self.home)
        for name in ("XDG_STATE_HOME", "XDG_CONFIG_HOME"):
            os.environ.pop(name, None)

    def run_tool(self, name: str, *args: object) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SKILL / name), *map(str, args)], capture_output=True, text=True, timeout=60
        )

    def page(self, name: str, text: str, folder: Path | None = None) -> Path:
        path = (folder or self.guides) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path
