"""What a reader saves in a guide: marks, questions and the place. On disk, next to the guide.

It belongs to the pull request, not to the file, so it survives a refresh, a rerun, a rebuild, a
new file name and an earlier version of the guide.
"""
from __future__ import annotations

import copy
import json
import re
import threading
from pathlib import Path

import record
from guides import write_whole
from identity import identity_of

FOLDER = ".prg-reader"
FORMAT = 1
BIGGEST = 4_000_000  # characters in one file
VERSIONS = 5  # of an item, that can be marked as read
_changing = threading.Lock()


class NotSaved(Exception):
    """The message says why, for the reader."""


def name_of(guide: Path, page: str) -> str:
    """The same name for every version of a guide."""
    known = record.read(page).get("guide") or identity_of(page).name or f"file-{guide.stem}"
    return re.sub(r"[^A-Za-z0-9._-]+", "-", str(known)).strip(".-")[:150] or "guide"


def file_for(guide: Path, page: str) -> Path:
    return guide.resolve().parent / FOLDER / f"{name_of(guide, page)}.json"


def empty() -> dict:
    return {"format": FORMAT, "read": {}, "closed": {}, "questions": [], "gone": [], "place": "", "note": "", "hidden": ""}


def load(file: Path) -> dict:
    try:
        found = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return empty()
    except (OSError, ValueError) as err:
        raise NotSaved(f"What you saved in this guide cannot be read: {file}") from err
    if not isinstance(found, dict) or found.get("format") != FORMAT:
        raise NotSaved(f"What you saved in this guide is from another version of the PR guide: {file}")
    found = {**empty(), **found}
    whole = all(type(found[name]) is type(value) for name, value in empty().items())
    if not whole or not all(isinstance(one, dict) and one.get("id") for one in found["questions"]):
        raise NotSaved(f"What you saved in this guide cannot be read: {file}")
    return found


def text_of(value: object, most: int = 4000) -> str:
    if not isinstance(value, str) or len(value) > most:
        raise NotSaved("This change is not one that a guide makes")
    return value


def question_of(value: object) -> dict:
    if not isinstance(value, dict) or not value.get("id"):
        raise NotSaved("This change is not one that a guide makes")
    text_of(value["id"])
    return value


def change(saved: dict, step: dict) -> None:
    """One change by the reader. Each names only what it touches, so two open pages do not undo each other."""
    what = step.get("do")
    questions = saved["questions"]
    if what in ("read", "close"):  # A closed risk is open again when its text changes.
        kept = saved["read" if what == "read" else "closed"]
        items = step.get("items")
        if not isinstance(items, dict):
            raise NotSaved("This change is not one that a guide makes")
        for name, mark in items.items():
            # Another tab can still show an earlier version, so an item keeps the marks of a few.
            marks = [one for one in kept.get(text_of(name), "").split() if one != text_of(mark, 100)]
            kept[name] = " ".join([*marks, mark][-VERSIONS:])
    elif what == "unread":
        for name in step.get("items") or []:
            saved["read"].pop(text_of(name), None)
    elif what == "open":
        for name in step.get("items") or []:
            saved["closed"].pop(text_of(name), None)
    elif what == "note":
        saved["note"] = text_of(step.get("note"), 200_000)
    elif what == "ask":  # A new question, or a changed one.
        question = question_of(step.get("question"))
        at = next((at for at, one in enumerate(questions) if one["id"] == question["id"]), None)
        if at is None:
            # A part of a question that was deleted meanwhile does not bring it back.
            if question.get("question") and question["id"] not in saved["gone"]:
                questions.append(question)
        else:
            questions[at] = {**questions[at], **question}
    elif what == "bring":  # Questions that a browser kept before the list saved them.
        known = {one["id"] for one in questions} | set(saved["gone"])
        questions += [one for one in map(question_of, step.get("questions") or []) if one["id"] not in known]
    elif what == "delete":
        name = text_of(step.get("id"))
        saved["questions"] = [one for one in questions if one["id"] != name]
        saved["gone"] = [*(one for one in saved["gone"] if one != name), name]
    elif what == "hide":  # From the list. Holds the version of the guide that is hidden.
        saved["hidden"] = text_of(step.get("version"), 100)
    elif what == "place":
        saved["place"] = text_of(step.get("place"))
    else:
        raise NotSaved("This change is not one that a guide makes")


def save(file: Path, steps: list[dict]) -> dict:
    """Apply the changes to what is on disk now. One that is not a change of a guide does not stop the others."""
    with _changing:
        saved = load(file)
        for step in steps:
            trial = copy.deepcopy(saved)
            try:
                change(trial, step)
            except (NotSaved, AttributeError, TypeError):
                continue
            saved = trial
        text = json.dumps(saved, ensure_ascii=False, indent=1)
        if len(text) > BIGGEST:
            raise NotSaved("There is too much saved in this guide already")
        try:
            file.parent.mkdir(exist_ok=True, mode=0o700)
            write_whole(file, text)
        except OSError as err:
            raise NotSaved(f"This cannot be saved next to the guide. {err.strerror}: {file.parent}") from err
        return saved


def version(file: Path) -> str:
    """Changes when something was saved."""
    try:
        stat = file.stat()
        return f"{stat.st_mtime_ns}-{stat.st_size}"
    except OSError:
        return ""
