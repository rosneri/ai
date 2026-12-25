"""Draw the diagrams of a page in a browser that is on this computer, and say which ones fail."""
from __future__ import annotations

import html
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

NAMES = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "microsoft-edge", "brave-browser")
APPS = ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser")


def browser() -> str:
    """A browser that can draw without a window. Empty when there is none."""
    chosen = os.environ.get("PRG_BROWSER", "")
    if chosen:
        return chosen if chosen != "none" and Path(chosen).is_file() else ""
    for name in NAMES:
        found = shutil.which(name)
        if found:
            return found
    for folder in (Path("/Applications"), Path.home() / "Applications"):
        for name in APPS:
            app = folder / f"{name}.app" / "Contents" / "MacOS" / name
            if app.is_file():
                return str(app)
    # A browser that a test tool downloaded, the newest one.
    kept = [os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")]
    kept += [str(Path.home() / ".cache" / "ms-playwright"), str(Path.home() / "Library" / "Caches" / "ms-playwright")]
    for folder in filter(None, kept):
        for pattern in ("chromium-*/chrome-linux*/chrome", "chromium-*/chrome-mac*/*.app/Contents/MacOS/*"):
            found = sorted(Path(folder).glob(pattern), key=lambda path: path.stat().st_mtime)
            if found:
                return str(found[-1])
    return ""


def failed(page: Path) -> list[str] | None:
    """The first line of each diagram that cannot be drawn. None when nothing here can draw them."""
    program = browser()
    if not program:
        return None
    with tempfile.TemporaryDirectory(prefix="prg-") as profile:
        command = [
            program, "--headless=new", "--disable-gpu", "--no-first-run", "--disable-extensions",
            "--disable-background-networking", "--disable-component-update", "--disable-sync",
            "--host-resolver-rules=MAP * ~NOTFOUND",  # The page needs nothing from outside.
            f"--user-data-dir={profile}", "--virtual-time-budget=120000",
            "--dump-dom", page.resolve().as_uri(),
        ]  # fmt: skip
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.insert(1, "--no-sandbox")  # Browsers refuse to start for root with it.
        try:
            done = subprocess.run(command, capture_output=True, text=True, errors="replace", timeout=120)
        except (OSError, subprocess.TimeoutExpired):
            return None
    if "data-prg-drawn=" not in done.stdout:
        return None
    bad = re.findall(r'<pre class="mermaid[^"]*\bmm-fail\b[^"]*"[^>]*>(.*?)</pre>', done.stdout, re.S)
    return [" / ".join(html.unescape(text).split("\n")[:3]).strip()[:120] for text in bad]
