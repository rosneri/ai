"""Where a place in the code opens: at the right line in the user's editor, or on GitHub."""
from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import quote, unquote

import record
from content import Code
from editor import LINK, clone_of, open_link
from facts import is_own_copy
from identity import identity_of
from source import NoCode, Place, file_lines, find_again, lines_in, mark

DIFFERENT = "Your copy of the code is different there, so this opens on GitHub."
EDITORS = ("cursor", "vscode", "vscode-insiders", "windsurf")


def editor_here() -> str:
    """The editor whose terminal this runs in. Empty when that is not known."""
    chosen = os.environ.get("EDITOR_URL_BASE", "").split(":")[0]
    if chosen in EDITORS:
        return chosen
    if os.environ.get("CURSOR_TRACE_ID"):
        return "cursor"
    hints = " ".join(os.environ.get(name, "") for name in ("__CFBundleIdentifier", "VSCODE_GIT_ASKPASS_NODE", "PATH")).lower()
    if os.environ.get("TERM_PROGRAM") == "vscode" or "VSCODE_GIT_IPC_HANDLE" in os.environ:
        if "windsurf" in hints:
            return "windsurf"
        if "cursor" in hints:
            return "cursor"
        return "vscode-insiders" if "insiders" in hints else "vscode"
    return ""


def lines_on_disk(path: Path) -> tuple[str, ...]:
    return lines_in(path.read_bytes().decode("utf-8", "surrogateescape"))


def line_here(remembered: dict, place: Place, folder: Path) -> int:
    """The line in the user's copy that holds the code the guide means. 0 when the copy differs."""
    code = Code({"folder": remembered["folder"], "files": remembered["files"], "head": remembered["head"]}, remembered["code"])
    known = code.kept.get("line " + code.key(place))
    try:
        lines = lines_on_disk(folder / place.path)
        if not place.first:
            wanted = file_lines(remembered["folder"], remembered["head"], place.path)
            return 1 if wanted == lines else 0
    except (OSError, NoCode):
        return 0
    return code.find(place, lines) if known else 0


def open_old(page: str, link: str, repo: str) -> tuple[str, str]:
    """Open an editor link of a guide from before 0.6.0, when the line is the same as in the guide's commit."""
    match = LINK.match(link)
    path = Path(unquote(match.group(2))) if match else None
    clone = clone_of(path) if path else None
    if not match or not path or not clone:
        return "github", ""
    first = int(match.group(3) or 0)
    try:
        there = file_lines(str(clone), identity_of(page).head, path.relative_to(clone).as_posix())
        here = lines_on_disk(path)
    except (OSError, NoCode, ValueError):
        return "github", ""
    line = find_again(here, mark(there, first), first) if 0 < first <= len(there) else int(here == there)
    if not line:
        return "github", DIFFERENT
    place = f"{match.group(1)}://file{quote(str(path))}:{line}"
    answer, reason = open_link(place, repo)
    return ("github", reason) if answer == "refused" else (answer, place)


def open_proof(page: str, path: str, repo: str) -> tuple[str, str]:
    """Open the summary of a proof in the user's copy. Only one that the guide names, and never its player."""
    remembered = record.read(page)
    known = [one["path"] for one in remembered.get("proofs", []) if one["kind"] == "disk"]
    if path not in known:
        return "refused", "The guide names no such proof."
    file = Path(remembered["folder"]) / path / "summary.md"
    if not file.is_file():
        return "refused", f"This proof is not on this computer any more: {file.parent}"
    scheme = remembered.get("editor") or editor_here()
    if not scheme:
        return "refused", f"Your editor is not known. The proof is in {file.parent}"
    link = f"{scheme}://file{quote(str(file))}"
    local = repo.startswith("local/")
    answer, reason = open_link(link, "" if local else repo, remembered["folder"] if local else "")
    return answer, link if answer == "follow" else reason


def open_place(page: str, text: str, old: bool, repo: str, link: str = "") -> tuple[str, str]:
    """Open a place of a guide. The answer is "opened", "follow" and a link, or "github" and the reason."""
    remembered = record.read(page)
    if link and not remembered:
        return open_old(page, link, repo)
    try:
        place = Place.read(text, old)
    except NoCode:
        return "github", ""
    if old:
        return "github", ""  # It is not in the user's copy any more.
    if not remembered or is_own_copy(remembered["folder"]):
        return "github", ""
    scheme = remembered.get("editor") or editor_here()
    if not scheme:
        return "github", ""
    folder = Path(remembered["folder"])
    line = line_here(remembered, place, folder)
    if not line:
        return "github", DIFFERENT
    link = f"{scheme}://file{quote(str(folder / place.path))}:{line}"
    local = repo.startswith("local/")
    answer, reason = open_link(link, "" if local else repo, remembered["folder"] if local else "")
    if answer == "refused":
        return "github", reason
    return answer, link if answer == "follow" else ""
