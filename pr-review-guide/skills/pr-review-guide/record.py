"""What a guide remembers about itself, so that a later run knows what to keep and what is new.

It stands in the page, outside the review, as data that the browser does not run.
"""
from __future__ import annotations

import json
import re

from protect import hide_secrets

BLOCK = re.compile(r'<script type="application/json" id="prg-record">(.*?)</script>', re.S)
FORMAT = 1


def block_in(page: str) -> str:
    """The whole block. The page's last one: text of the pull request stands before it."""
    found = list(BLOCK.finditer(page, max(page.rfind("</main"), 0)))
    return found[-1].group(0) if found else ""


def read(page: str) -> dict:
    """The record, empty for a guide from before 0.6.0."""
    match = BLOCK.fullmatch(block_in(page))
    try:
        record = json.loads(match.group(1)) if match else {}
    except ValueError:
        return {}
    return record if isinstance(record, dict) and record.get("format") == FORMAT else {}


def without_secrets(value: object) -> object:
    """The same data with likely passwords and keys hidden in every text."""
    if isinstance(value, str):
        return hide_secrets(value)[0] if len(value) > 7 else value
    if isinstance(value, dict):
        return {name: without_secrets(one) for name, one in value.items()}
    return [without_secrets(one) for one in value] if isinstance(value, list) else value


def write(record: dict) -> str:
    text = json.dumps(without_secrets({"format": FORMAT, **record}), ensure_ascii=False, separators=(",", ":"))
    for sign in "<>&":
        text = text.replace(sign, f"\\u{ord(sign):04x}")
    return f'<script type="application/json" id="prg-record">{text}</script>'
