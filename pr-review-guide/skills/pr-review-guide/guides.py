"""What the guide tools share: where guides live, and how to read and write them safely."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from typing import Iterable

SKILL = Path(__file__).resolve().parent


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


USUAL = ("~/pr-review-guides", "~/Developer/tickets/*/reviews")


def folders_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME", "")
    return (Path(base) if base.startswith("/") else Path.home() / ".config") / "pr-review-guide" / "folders.txt"


def usual_places() -> list[str]:
    """Where guides are, one for each line of the user's own file. A * stands for the name of a ticket."""
    try:
        text = folders_file().read_text(encoding="utf-8-sig")
        lines = [re.sub(r"\s#\s.*", "", line).strip().strip("\"'") for line in text.splitlines()]
    except (OSError, UnicodeDecodeError):
        lines = []
    own = [line.rstrip("/") for line in lines if line.startswith(("/", "~/"))]
    return own or list(USUAL)


def new_guides_folder() -> Path:
    """Where a new guide goes: the first place that is one folder."""
    return Path(next((place for place in usual_places() if "*" not in place), USUAL[0])).expanduser()


def left_behind() -> list[Path]:
    """The usual folders with guides that the list does not show, because the user named others."""
    return [root for root in default_roots(USUAL) if root not in default_roots() and html_files(root)]


def default_roots(places: Iterable[str] = ()) -> list[Path]:
    """The folders that hold guides without being asked for by name."""
    roots: dict[Path, None] = {}
    named = list(places or usual_places())
    if not any("*" not in place for place in named):
        named.append(USUAL[0])  # New guides go there: see new_guides_folder.
    for place in named:
        path = Path(place).expanduser()
        fixed = next((folder for folder in path.parents if "*" not in str(folder)), path)
        try:
            found = sorted(fixed.glob(str(path.relative_to(fixed)))) if "*" in place else [path]
        except (OSError, ValueError, NotImplementedError):
            continue
        roots.update(dict.fromkeys(root for root in found if root.is_dir()))
    return list(roots)


def ticket_of(guide: Path) -> str:
    """The name of the ticket whose folder holds a guide. Empty when it is in no such folder."""
    for place in usual_places():
        before, star, after = str(Path(place).expanduser()).partition("*")
        if not star:
            continue
        folder, _slash, start = before.rpartition("/")
        for real in dict.fromkeys((folder, os.path.realpath(folder or "/").rstrip("/"))):  # It can be a symbolic link.
            pattern = re.escape(f"{real}/{start}") + "([^/]*)" + "[^/]*".join(map(re.escape, after.split("*")))
            found = re.fullmatch(pattern, str(guide.parent))
            if found:
                return found.group(1)
    parts = guide.parts  # A guide from another folder that is built the same way.
    if guide.parent.name == "reviews" and "tickets" in parts[:-2]:
        return parts[parts.index("tickets") + 1]
    return ""


def html_files(folder: Path) -> list[Path]:
    """The pages directly in a folder. Hidden files are not guides."""
    try:
        return sorted(p for p in folder.glob("*.html") if not p.name.startswith(".") and p.is_file())
    except OSError:
        return []


def is_copy(html: str) -> bool:
    """Whether this is a copy to send (share.py). It is nobody's guide: no run changes it."""
    return re.search(r'<main\b[^>]* data-copy="', html) is not None


def looks_like_guide(html: str) -> bool:
    return "<main" in html and not is_copy(html) and ("Review guide" in html or 'id="tldr"' in html or "<details" in html)


def review_in(page: str) -> str:
    """The review: everything in <main>, the tag included. Empty when there is none.

    It starts at the first <main> after the page's own title and ends at the last </main>. Any
    other <main> tag is text from the pull request.
    """
    start = max(page.find("</title>"), 0)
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
