"""Keep a pull request from getting control through its guide.

The text of a pull request is data. If a piece of it reaches the page as live HTML,
because it was not escaped, it is shown as text instead. Likely passwords and keys
are replaced by a visible mark.
"""
from __future__ import annotations

import html
import re

TAGS = set(
    "a abbr b blockquote br button caption code col colgroup dd del details div dl dt em figcaption figure "
    "h1 h2 h3 h4 h5 h6 hr i img ins kbd li mark ol p pre q s samp section small span strong sub summary sup "
    "table tbody td tfoot th thead time tr u ul var wbr "
    "svg g path rect circle ellipse line polyline polygon text tspan defs marker title desc".split()
)
ATTRIBUTES = set(
    "class id title href type open hidden start reversed value colspan rowspan scope role lang dir datetime "
    "target rel alt src width height style "
    "xmlns viewbox preserveaspectratio d x y x1 y1 x2 y2 cx cy r rx ry dx dy points transform fill stroke "
    "stroke-width stroke-dasharray stroke-linecap stroke-linejoin opacity fill-opacity stroke-opacity "
    "text-anchor dominant-baseline font-size font-weight font-family marker-start marker-mid marker-end "
    "markerwidth markerheight refx refy orient".split()
)
ATTRIBUTE = re.compile(r"""\s+([A-Za-z_:][\w:.-]*)(?:\s*=\s*("[^"]*"|'[^']*'|[^\s"'=<>`]+))?""")
PIECE = re.compile(r"""</?([A-Za-z][A-Za-z0-9]*)((?:"[^"]*"|'[^']*'|[^<>"'])*)>|<(?=[A-Za-z/!?])""", re.S)
LINK = re.compile(r"(?:https?://|(?:cursor|vscode|vscode-insiders|windsurf)://file/|#|/g/)", re.I)
PAGE_LINK = re.compile(r"(?:file:///|\.{0,2}/)?[^:]*\.html(?:[#?].*)?$", re.I)
PICTURE = re.compile(r"data:image/(?:png|jpeg|gif|webp);base64,[A-Za-z0-9+/=\s]*$", re.I)
STYLE = re.compile(r"[\w\s:;%.,#()'\"/+-]*$")
STYLE_BAD = re.compile(r"url|image|expression|position|import|behavior|content", re.I)


def safe_attribute(tag: str, name: str, value: str) -> bool:
    name = name.lower()
    value = html.unescape(value)
    if name.startswith(("data-", "aria-")):
        return True
    if name not in ATTRIBUTES:
        return False
    if name == "href":
        link = value.strip()
        return tag == "a" and re.search(r"[\x00-\x20]", link.rstrip()) is None and bool(
            not link or LINK.match(link) or PAGE_LINK.match(link)
        )
    if name == "src":
        return tag == "img" and PICTURE.match(value) is not None
    if name == "style":
        return STYLE.match(value) is not None and not STYLE_BAD.search(value)
    if name == "type":
        return tag != "button" or value == "button"
    return "url(" not in value.lower().replace("url(#", "") and "javascript:" not in value.lower()


def safe_tag(tag: str, attributes: str) -> bool:
    if tag.lower() not in TAGS:
        return False
    rest = re.sub(r"\s*/?$", "", attributes)
    place = 0
    while place < len(rest):
        match = ATTRIBUTE.match(rest, place)
        if not match or not safe_attribute(tag.lower(), match.group(1), (match.group(2) or "").strip("\"'")):
            return False
        place = match.end()
    return True


def safe_comment(text: str) -> bool:
    """Browsers end some comments early. Those could hide a tag from this check."""
    return not text[4:].startswith((">", "->")) and "--!>" not in text and "<!--" not in text[4:]


def show_code_as_text(main: str) -> tuple[str, int]:
    """The review with everything that a guide does not need shown as text, and how often that happened."""
    count = 0
    done = []
    place = 0
    while piece := PIECE.search(main, place):
        text, name = piece.group(0), piece.group(1)
        end = piece.end()
        safe = False
        if main.startswith("<!--", piece.start()):
            close = main.find("-->", piece.start() + 4)
            end = close + 3
            safe = close > 0 and safe_comment(main[piece.start() : end])
        elif name:
            safe = name.lower() in TAGS if text.startswith("</") else safe_tag(name, piece.group(2))
        done.append(main[place : piece.start()])
        if safe:
            done.append(main[piece.start() : end])
            place = end
        else:
            # Only its first sign changes. What follows can hold more.
            count += not text.startswith("</")
            done.append("&lt;")
            place = piece.start() + 1
    done.append(main[place:])
    return "".join(done), count


QUOTE = r"(?:\"|'|`|&quot;|&#39;|&#x27;)"
NOT_REAL = re.compile(
    r"^(?:\W*|.*(?:example|changeme|change_me|placeholder|dummy|sample|your[-_]|xxx|\*\*\*|\.\.\.|\$\{|\{\{|"
    r"%s|&lt;|<|process\.env|os\.environ|\[hidden).*)$",
    re.I | re.S,
)
BETWEEN = r"(?:\\[nr]|[\s\"'`,;|>\\]|\+(?=\s)|&quot;|&#39;|&#x27;|-(?!-))*"  # between the lines of a key
SECRETS = [
    (
        "private key",
        re.compile(
            r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:"
            r"[\w+/=\s\\\"'`,;:|&#-]{0,8000}?-----END [A-Z ]*PRIVATE KEY-----"  # a whole one
            rf"|(?:{BETWEEN}[A-Za-z0-9+/=]{{16,}})+)"  # the beginning of one
        ),
    ),
    ("GitHub token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})\b")),
    ("AWS key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("Anthropic key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}")),
    ("OpenAI key", re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{32,}")),
    ("Stripe key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}\b")),
    ("Slack token", re.compile(r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}|https://hooks\.slack\.com/services/[A-Za-z0-9/]{20,}")),
    ("Google key", re.compile(r"\bAIza[A-Za-z0-9_-]{35}\b")),
    ("npm token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("SendGrid key", re.compile(r"\bSG\.[A-Za-z0-9_-]{16,}\.[A-Za-z0-9_-]{16,}")),
    ("signed token", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("password in an address", re.compile(r"(?<=://)([^\s/:@\"'<>&]+:)([^\s/@\"'<>]{3,})(?=@)")),
    (
        "password",
        re.compile(
            rf"(?i)((?<![\w.-])[\w.-]*(?:password|passwd|passphrase|pwd){QUOTE}?\s*(?::|=|=&gt;)\s*{QUOTE})"
            rf"((?:(?!{QUOTE})[^\s<]){{6,}})(?={QUOTE})"
        ),
    ),
    (
        "key",
        re.compile(
            rf"(?i)((?<![\w.-])[\w.-]*(?:secret|token|api[_-]?key|access[_-]?key|private[_-]?key|encryption[_-]?key)"
            rf"{QUOTE}?\s*(?::|=|=&gt;)\s*{QUOTE})((?:(?!{QUOTE})[^\s<]){{16,}})(?={QUOTE})"
        ),
    ),
    (
        "password",
        re.compile(
            r"(?m)(^[+\- ]?[ \t]*(?:export )?[A-Z][A-Z0-9_]*(?:PASSWORD|SECRET|TOKEN|_KEY)[A-Z0-9_]*[ \t]*[=:][ \t]*)"
            r"([^\s\"'<>$(){}&]{8,})(?=\s*$|<)"
        ),
    ),
]


def made_of_words(value: str) -> bool:
    """Whether a value reads like a name or a label: "user.v2.settings" does, "x7Kq2mZ" does not."""
    pieces = re.findall(r"[A-Z]?[a-z]+|[A-Z]+|\d+", value)
    size = sum(map(len, pieces))
    digits = sum(len(piece) for piece in pieces if piece.isdigit())
    return size >= 3.5 * len(pieces) and digits <= size / 5


def not_secret(kind: str, value: str) -> bool:
    """Words for a person, sample values and names of settings stand where a secret could."""
    if NOT_REAL.match(value):
        return True
    if kind == "password":
        one_word = not re.search(r"[-._:/]", value)
        return not re.search(r"[\d@#$%^&*]", value) or (not one_word and made_of_words(value))
    return kind == "key" and (not re.search(r"\d", value) or made_of_words(value))


def hide_secrets(main: str) -> tuple[str, list[str]]:
    """The review with likely passwords and keys replaced by a mark, and what kinds there were."""
    kinds: dict[str, None] = {}
    for kind, pattern in SECRETS:

        def one(match: re.Match[str], kind: str = kind) -> str:
            before, value = match.groups() if match.re.groups else ("", match.group(0))
            if kind != "private key" and not_secret(kind, value):
                return match.group(0)
            kinds[kind] = None
            # As many lines as there were, so that no line number after it is wrong.
            return before + "\n".join([f"[hidden: {kind}]"] * (value.count("\n") + 1))

        main = pattern.sub(one, main)
    return main, list(kinds)


def note(text: str) -> str:
    return f'<p class="guard"><b>Careful:</b> {text}</p>\n'


def protect(main: str) -> tuple[str, list[str]]:
    """The whole review, <main> tag included, made safe to open. And what it found, in plain words."""
    opening = re.match(r"<main\b[^>]*>", main)
    closing = main.rfind("</main")
    if not opening or closing < opening.end():
        raise ValueError("not a review")
    start = opening.group(0)
    if not re.fullmatch(r'<main(?:\s+data-[a-z-]+="[^"<>]*")*\s*>', start):
        start = "<main>"
    inner, count = show_code_as_text(main[opening.end() : closing])
    inner, kinds = hide_secrets(inner)
    found = []
    if count:
        found.append(
            f"{count} {'piece' if count == 1 else 'pieces'} of page code in this guide {'is' if count == 1 else 'are'} "
            "shown as text and did not run. It can come from the pull request."
        )
    marks = list(dict.fromkeys(re.findall(r"\[hidden: ([\w ]+)\]", inner)))
    if kinds or marks and 'class="guard"' not in inner:
        what = ", ".join(marks)
        found.append(
            f"This pull request contains what looks like a secret ({what}). It is hidden here. "
            "It is still in the pull request, so treat it as leaked."
        )
    notes = "".join(map(note, found))
    if notes:
        header = re.search(r'(?:<div class="meta[^"]*">.*?</div>\s*)+', inner, re.S)
        place = header.end() if header else 0
        inner = inner[:place] + notes + inner[place:]
    return f"{start}{inner}</main>", found
