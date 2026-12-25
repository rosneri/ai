#!/usr/bin/env python3
"""The sample guide of the README, in the design of now. Run it after a change to the design or the version.

python3 sample_page.py [GUIDE]   With GUIDE, the sample becomes a copy of that guide.
"""
from __future__ import annotations

import sys
from pathlib import Path

from sample import SKILL

from guides import review_in
from page import build, template
from refresh import extract_title
from share import copy_of

SAMPLE = SKILL.parents[1] / "sample" / "guide.html"
LIBRARIES = "../skills/pr-review-guide/vendor/"


def now(page: str) -> str:
    return build(review_in(page), extract_title(page) or "", template(), LIBRARIES)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        guide = Path(sys.argv[1])
        made = copy_of(guide.read_text(encoding="utf-8"), guide, LIBRARIES)
    else:
        made = now(SAMPLE.read_text(encoding="utf-8"))
    SAMPLE.write_text(made, encoding="utf-8")
