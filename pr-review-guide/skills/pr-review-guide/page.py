"""Build a guide page: the current design around a review, with only this tool's own scripts allowed."""
from __future__ import annotations

import base64
import hashlib
import html
import re
import shutil
from pathlib import Path

from guides import SKILL, tool_version

DESIGN = SKILL / "design"
# In the order they run. The first one runs before the page is drawn.
SCRIPTS = (
    "theme", "core", "saved", "order", "peek", "open", "views", "marks", "first", "code", "diagrams", "questions", "keys", "reading", "send"
)  # fmt: skip
VENDOR = SKILL / "vendor"
# Next to a guide opened from disk. The list serves them from LIBRARY_URL.
LIBRARY_FOLDER = ".prg-lib"
LIBRARY_URL = "/__prg_lib/"
SCRIPT = re.compile(r"<script>(.*?)</script>", re.S)


def policy(scripts: str, connect: str = "'none'") -> str:
    """What the browser lets the page do. The page can send nothing out and loads nothing from outside."""
    return (
        "default-src 'none'; "
        f"script-src {scripts} 'strict-dynamic'; "
        "style-src 'unsafe-inline'; img-src data:; font-src data:; "
        f"connect-src {connect}; base-uri 'none'; form-action 'none'"
    )


def swap(pattern: str, new: str, text: str) -> str:
    """Replace the first match with `new` as it is. A plain re.sub reads backslashes in `new`."""
    return re.sub(pattern, lambda _match: new, text, count=1, flags=re.S)


def template() -> str:
    """The design as one page without a review: the shell with its styles and scripts in it."""
    sheets = [*sorted(VENDOR.glob("*.css")), DESIGN / "colors.css", DESIGN / "style.css"]
    styles = "".join(f"<style>\n{sheet.read_text(encoding='utf-8')}</style>\n" for sheet in sheets)
    first, *rest = (
        f"<script>\n{(DESIGN / f'{name}.js').read_text(encoding='utf-8')}</script>\n" for name in SCRIPTS
    )
    text = (DESIGN / "shell.html").read_text(encoding="utf-8")
    text = text.replace('data-prg-version=""', f'data-prg-version="{tool_version()}"', 1)
    text = text.replace("  </head>", first + styles + "  </head>", 1)
    return text.replace("  </body>", "".join(rest) + "  </body>", 1)


def list_page() -> str:
    """The page of the list."""
    return plain_page(DESIGN / "list.html", ("core", "list"))


def problem_page(title: str, text: str, back: str) -> str:
    """What the list shows in place of a page that it cannot show."""
    page = plain_page(DESIGN / "problem.html")
    for name, value in {"TITLE": title, "TEXT": text, "BACK": back}.items():
        page = page.replace(name, html.escape(value))
    return page


def plain_page(shell: Path, scripts: tuple[str, ...] = ()) -> str:
    """A page of the list, in the colors and the theme of a guide."""

    def read(name: str) -> str:
        return (DESIGN / name).read_text(encoding="utf-8")

    head = f"<script>\n{read('theme.js')}</script>\n<style>\n{read('colors.css')}{read('list.css')}</style>\n"
    rest = "".join(f"<script>\n{read(f'{name}.js')}</script>\n" for name in scripts)
    text = shell.read_text(encoding="utf-8")
    return text.replace("  </head>", head + "  </head>", 1).replace("  </body>", rest + "  </body>", 1)


def design(text: str) -> str:
    """A short text that changes when the design changes."""
    without_review = re.sub(r"<main\b.*</main>", "", text, flags=re.S)
    return hashlib.sha256(without_review.encode()).hexdigest()[:12]


def own_scripts(text: str) -> str:
    """The hashes that let this tool's scripts run, and no others."""
    return " ".join(
        "'sha256-" + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() + "'"
        for script in SCRIPT.findall(text)
    )


def build(
    main: str,
    title: str,
    text: str,
    library: str = f"{LIBRARY_FOLDER}/",
    policed: bool = True,
    remembered: str = "",
    more: str = "",
    marks: str = "",
) -> str:
    """The page. `text` comes from template(). With policed, the page carries its own rules.

    `remembered` is the guide's record (record.py). It stands after the review. `more` stands before
    the scripts, and `marks` says which scripts besides this tool's own may run (share.py).
    """
    head = f'data-prg-chrome="{design(text)}" data-prg-lib="{library}"'
    page = text.replace('data-prg-chrome=""', head, 1)
    if policed:
        allowed = f"{own_scripts(text)} {marks}".strip()
        rules = f'<meta http-equiv="Content-Security-Policy" content="{policy(allowed)}" />'
        page = page.replace('<meta charset="utf-8" />', f'<meta charset="utf-8" />\n    {rules}', 1)
    page = swap(r"<main\b[^>]*>.*</main>", main + remembered + more, page)
    return swap(r"<title>.*?</title>", title, page) if title else page


def place_libraries(folder: Path) -> None:
    """Put the libraries next to the guides in a folder, for guides opened from disk."""
    target = folder / LIBRARY_FOLDER
    for file in VENDOR.glob("*.js"):
        copy = target / file.name
        if not copy.exists() or copy.stat().st_size != file.stat().st_size:
            target.mkdir(exist_ok=True)
            shutil.copyfile(file, copy)
