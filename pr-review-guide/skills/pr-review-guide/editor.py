"""Open a file link from a guide in the user's editor, and only a file the guide may point at."""
from __future__ import annotations

import plistlib
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote
from xml.parsers.expat import ExpatError

LINK = re.compile(r"^(cursor|vscode|vscode-insiders|windsurf)://file(/.+?)(?::(\d+))?(?::(\d+))?$")


def clone_of(path: Path) -> Path | None:
    """The nearest folder above the file that is a clone or a worktree."""
    return next((folder for folder in path.parents if (folder / ".git").exists()), None)


def in_a_clone(folder: Path) -> bool:
    """Whether a pull request could have put a file here. A home folder kept in git does not count."""
    home = Path.home().resolve()
    return any((p / ".git").exists() for p in (folder, *folder.parents) if p != home and p not in home.parents)


def workspace_for(path: Path) -> Path | None:
    """The user's workspace around the file: <folder>/<folder>.code-workspace, never one from a clone."""
    for folder in path.parents:
        workspace = folder / f"{folder.name}.code-workspace"
        if workspace.is_file() and not in_a_clone(folder):
            return workspace
    return None


def clone_is_for(clone: Path, repo: str) -> bool:
    """Whether the clone belongs to the repository. A fork has another owner and the same name."""
    try:
        done = subprocess.run(["git", "-C", str(clone), "remote", "-v"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return False
    name = re.escape(repo.split("/")[-1])
    return re.search(rf"[/:]{name}(?:\.git)?/?\s", done.stdout, re.I) is not None


def editor_cli(scheme: str) -> str | None:
    """The CLI of the app that owns the URL scheme. The app name can differ from the scheme."""
    for apps in (Path("/Applications"), Path.home() / "Applications"):
        for app in sorted(apps.glob("*.app")):
            try:
                with (app / "Contents" / "Info.plist").open("rb") as f:
                    info = plistlib.load(f)
            except (OSError, ValueError, ExpatError):
                continue
            schemes = [
                name
                for entry in info.get("CFBundleURLTypes", [])
                for name in entry.get("CFBundleURLSchemes", [])
            ]
            if scheme not in schemes:
                continue
            names = {"vscode": "code", "vscode-insiders": "code-insiders"}
            cli = app / "Contents" / "Resources" / "app" / "bin" / names.get(scheme, scheme)
            if cli.is_file():
                return str(cli)
    return shutil.which({"vscode": "code", "vscode-insiders": "code-insiders"}.get(scheme, scheme))


def open_link(link: str, repo: str, own: str = "") -> tuple[str, str]:
    """Open an editor link in the window of its workspace.

    The answer is "opened", "follow" when the browser may follow the link itself, or
    "refused" with a reason. `repo` is the guide's repository, empty when it is not known.
    `own` is the folder of a repository that is not on GitHub.
    """
    match = LINK.match(link)
    if not match:
        return "refused", "This link does not name a file."
    scheme, raw, line, column = match.groups()
    path = Path(unquote(raw))
    try:
        real = path.resolve(strict=True)
    except (OSError, RuntimeError):
        return "refused", f"This file is not on this computer: {path}"
    workspace = workspace_for(real)
    if real.suffix == ".code-workspace":
        if real != workspace:
            return "refused", f"This workspace is not your own, so it stays closed: {path}"
    else:
        clone = clone_of(real)
        if clone and repo and not clone_is_for(clone, repo):
            return "refused", f"This file is outside your copy of {repo}: {path}"
        mine = own and clone and clone.resolve() == Path(own).resolve()
        if not real.is_file() or not (clone and repo or mine or workspace):
            return "refused", f"This file is outside your workspace: {path}"
    cli = editor_cli(scheme) if workspace else None
    if cli is None:
        return "follow", ""
    command = [cli, str(workspace)]
    if real != workspace:
        command += ["--goto", ":".join(filter(None, (str(path), line, column)))]
    try:
        done = subprocess.run(command, capture_output=True, timeout=30).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        done = False
    return ("opened", "") if done else ("follow", "")
