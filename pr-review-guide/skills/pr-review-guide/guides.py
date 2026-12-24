"""What the guide tools share: where guides live, and how to read and write them safely."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent
TEMPLATE = SKILL / "template.html"


def tool_version() -> str:
    """The version in the plugin manifest, or "unknown" in a copy without one."""
    try:
        manifest = json.loads((SKILL.parents[1] / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        return str(manifest["version"])
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return "unknown"


def state_dir() -> Path:
    """A private folder for what the tools remember between runs."""
    base = os.environ.get("XDG_STATE_HOME", "")
    root = Path(base) if base.startswith("/") else Path.home() / ".local" / "state"
    folder = root / "pr-review-guide"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    return folder


def default_roots() -> list[Path]:
    """The folders that hold guides without being asked for by name."""
    home = Path.home()
    roots = [home / "pr-review-guides"]
    try:
        roots.extend(sorted((home / "Developer" / "tickets").glob("*/reviews")))
    except OSError:
        pass
    return [root for root in roots if root.is_dir()]


def html_files(folder: Path) -> list[Path]:
    """The pages directly in a folder. Hidden files are not guides."""
    try:
        return sorted(p for p in folder.glob("*.html") if not p.name.startswith(".") and p.is_file())
    except OSError:
        return []


def looks_like_guide(html: str) -> bool:
    return "<main" in html and ("Review guide" in html or 'id="tldr"' in html or "<details" in html)


def review_in(page: str) -> str:
    """The review: everything in <main>, the tag included. Empty when there is none.

    It starts at the first <main> after the page's own title and sidebar, and ends at the last
    </main>. Any other <main> tag is text from the pull request.
    """
    start = max(page.find("</title>"), 0)
    start = max(page.find("</aside>", start), start)
    match = re.compile(r"<main\b[^>]*>.*</main\s*>", re.S | re.I).search(page, start)
    return match.group(0) if match else ""


def read_whole(path: Path) -> str:
    """The text as it is on disk, line endings included."""
    with path.open(encoding="utf-8", newline="") as f:
        return f.read()


def write_whole(path: Path, text: str, same_age: bool = False) -> None:
    """Write next to the file, then swap it in. A reader never sees half a file.

    same_age keeps the file's date, so a new design does not move a guide up in the list.
    """
    target = path.resolve()
    before = target.stat() if target.exists() else None
    mode = before.st_mode & 0o777 if before else 0o600
    fd, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.chmod(name, mode)
        if before and same_age:
            os.utime(name, ns=(before.st_atime_ns, before.st_mtime_ns))
        os.replace(name, target)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise
