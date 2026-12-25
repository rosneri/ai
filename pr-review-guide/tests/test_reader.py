import json
import os
import unittest

from lab import LOCKED, PullCase, filled

import reader
from opening import open_place


class Saved(PullCase):
    """What a reader saves belongs to the pull request."""

    def setUp(self) -> None:
        super().setUp()
        self.write()
        self.file = reader.file_for(self.guide, self.page())

    def test_two_pages_do_not_undo_each_other(self) -> None:
        reader.save(self.file, [{"do": "read", "items": {"a": "1"}}])
        reader.save(self.file, [{"do": "read", "items": {"b": "2"}}, {"do": "place", "place": "#b"}])
        reader.save(self.file, [{"do": "unread", "items": ["a"]}])
        self.assertEqual(reader.load(self.file)["read"], {"b": "2"})
        self.assertEqual(self.file.name, "acme-api-7.json")
        self.assertEqual(self.file.parent.stat().st_mode & 0o077, 0)

    def test_questions(self) -> None:
        first, second = {"id": "1", "question": "Why?"}, {"id": "2", "question": "How?"}
        reader.save(self.file, [{"do": "ask", "question": first}, {"do": "bring", "questions": [second, first]}])
        reader.save(self.file, [{"do": "ask", "question": {"id": "1", "closed": True}}, {"do": "delete", "id": "2"}])
        # Another browser still has the deleted one.
        saved = reader.save(self.file, [{"do": "bring", "questions": [second]}])
        self.assertEqual(saved["questions"], [{**first, "closed": True}])

    def test_a_closed_risk_and_a_note(self) -> None:
        reader.save(self.file, [{"do": "close", "items": {"a": "1", "b": "2"}}, {"do": "note", "note": "Ask Dana"}])
        saved = reader.save(self.file, [{"do": "open", "items": ["b"]}])
        self.assertEqual((saved["closed"], saved["read"], saved["note"]), ({"a": "1"}, {}, "Ask Dana"))

    def test_a_broken_file_is_not_replaced(self) -> None:
        self.file.parent.mkdir()
        self.file.write_text("{ half", encoding="utf-8")
        with self.assertRaises(reader.NotSaved):
            reader.save(self.file, [{"do": "place", "place": "#a"}])
        self.assertEqual(self.file.read_text(encoding="utf-8"), "{ half")

    def test_strange_changes(self) -> None:
        for step in ({"do": "read", "items": ["a"]}, {"do": "x"}, {"do": "ask", "question": {}}, {"do": "place", "place": 5}, "text"):
            # What is not a change does not keep the others from being saved.
            saved = reader.save(self.file, [step, {"do": "place", "place": "#b"}])
            self.assertEqual(saved, {**reader.empty(), "place": "#b"})

    def test_a_deleted_question_does_not_come_back_in_part(self) -> None:
        reader.save(self.file, [{"do": "ask", "question": {"id": "1", "question": "Why?"}}, {"do": "delete", "id": "1"}])
        saved = reader.save(self.file, [{"do": "ask", "question": {"id": "1", "copied": True}}])
        self.assertEqual(saved["questions"], [])

    def test_long_names_and_places(self) -> None:
        name = "f-" + "a" * 300
        saved = reader.save(self.file, [{"do": "read", "items": {name: "1"}}, {"do": "place", "place": "#" + "%D0%9A" * 60}])
        self.assertIn(name, saved["read"])
        self.assertTrue(saved["place"])

    def test_a_mark_holds_for_each_version_that_was_read(self) -> None:
        reader.save(self.file, [{"do": "read", "items": {"a": "2"}}])
        self.assertEqual(reader.save(self.file, [{"do": "read", "items": {"a": "1"}}])["read"], {"a": "2 1"})

    def test_a_file_with_other_things_in_it(self) -> None:
        self.file.parent.mkdir()
        for text in ('{"format": 1, "read": [], "questions": null}', '{"format": 1, "questions": ["a"]}', "[]"):
            self.file.write_text(text, encoding="utf-8")
            with self.assertRaises(reader.NotSaved):
                reader.load(self.file)

    def test_the_file_is_the_same_for_every_version(self) -> None:
        reader.save(self.file, [{"do": "read", "items": {"a": "1"}}])
        self.start("7", "--repo", self.repo, "--scratch")
        self.finish(filled())
        self.assertEqual(reader.file_for(self.guide, self.page()), self.file)
        self.assertEqual(json.loads(self.file.read_text())["read"], {"a": "1"})


class Opening(PullCase):
    """A link opens the right line in the editor, or the code on GitHub."""

    def setUp(self) -> None:
        super().setUp()
        for name in ("TERM_PROGRAM", "CURSOR_TRACE_ID", "VSCODE_GIT_IPC_HANDLE"):
            os.environ.pop(name, None)
        os.environ["EDITOR_URL_BASE"] = "cursor://file"
        self.write()
        self.at = f"{self.repo}/src/card.repository.ts"

    def open(self, place: str, old: bool = False) -> "tuple[str, str]":
        return open_place(self.page(), place, old, "acme/api")

    def test_the_line_is_as_the_guide_shows_it(self) -> None:
        self.assertEqual(self.open("src/card.repository.ts:9"), ("follow", f"cursor://file{self.at}:9"))

    def test_the_line_moved(self) -> None:
        (self.repo / "src/card.repository.ts").write_text("// one\n// two\n" + LOCKED, encoding="utf-8")
        self.assertEqual(self.open("src/card.repository.ts:9"), ("follow", f"cursor://file{self.at}:11"))

    def test_the_same_line_stands_twice(self) -> None:
        text = LOCKED.replace('status: "reissued"', 'status: "closed"')
        self.commit("the same words", {"src/card.repository.ts": text})
        self.push()
        line = [at for at, one in enumerate(text.split("\n"), 1) if 'status: "closed"' in one]
        self.start("7", "--repo", self.repo, "--scratch")
        self.finish(filled().replace('data-at="src/transfer.service.ts:6"', f'data-at="src/card.repository.ts:{line[1]}"'))
        (self.repo / "src/card.repository.ts").write_text("//\n" * (line[1] - line[0]) + text, encoding="utf-8")
        there = 2 * line[1] - line[0]
        self.assertEqual(self.open(f"src/card.repository.ts:{line[1]}"), ("follow", f"cursor://file{self.at}:{there}"))

    def test_a_repository_that_is_not_on_github(self) -> None:
        self.git("remote", "remove", "origin")
        self.start("main...lock", "--repo", self.repo)
        self.finish(filled(), code=1)  # Its description is not there to quote.
        found = open_place(self.page(), "src/card.repository.ts:9", False, "local/api")
        self.assertEqual(found, ("follow", f"cursor://file{self.at}:9"))

    def test_the_copy_differs(self) -> None:
        self.git("switch", "-q", "main")
        answer, reason = self.open("src/card.repository.ts:9")
        self.assertEqual(answer, "github")
        self.assertIn("different there", reason)

    def test_the_file_is_gone(self) -> None:
        (self.repo / "src/card.repository.ts").unlink()
        self.assertEqual(self.open("src/card.repository.ts:9")[0], "github")

    def test_code_from_before_the_change(self) -> None:
        self.assertEqual(self.open("src/card.repository.ts:9", old=True)[0], "github")

    def test_no_known_editor(self) -> None:
        os.environ.pop("EDITOR_URL_BASE")
        self.start("7", "--repo", self.repo, "--scratch")
        self.finish(filled())
        self.assertEqual(self.open("src/card.repository.ts:9"), ("follow", f"cursor://file{self.at}:9"))  # Remembered.
        self.guide.write_text(self.page().replace('"editor":"cursor"', '"editor":""'), encoding="utf-8")
        self.assertEqual(self.open("src/card.repository.ts:9"), ("github", ""))

    def test_a_guide_from_before(self) -> None:
        from refresh import link_to_github

        from identity import Identity

        head = self.git("rev-parse", "HEAD")
        link = f'<a class="file" href="cursor://file{self.at}:9">src/card.repository.ts:9</a>'
        button = f'<a class="btn" href="cursor://file{self.repo}/src/transfer.service.ts:7">Open file</a>'
        workspace = f'<a class="btn" href="cursor://file{self.repo}/x.code-workspace">Open ticket workspace</a>'
        review = f'<main data-repo="acme/api" data-pr="7" data-branch="" data-base="" data-head="{head}">{link}{button}{workspace}</main>'
        new = link_to_github(review, Identity("acme/api", 7, head=head))
        self.assertIn(f'href="https://github.com/acme/api/blob/{head}/src/card.repository.ts#L9" data-at="src/card.repository.ts:9"', new)
        self.assertIn("blob/" + head + "/src/transfer.service.ts#L7", new)
        self.assertIn(workspace, new)
        self.assertEqual(link_to_github(new, Identity("acme/api", 7, head=head)), new)
        editor = f"cursor://file{self.at}:9"
        self.assertEqual(open_place(new, "src/card.repository.ts:9", False, "acme/api", editor), ("follow", editor))
        self.git("switch", "-q", "main")
        self.assertEqual(open_place(new, "src/card.repository.ts:9", False, "acme/api", editor)[0], "github")

    def test_a_place_outside_the_copy(self) -> None:
        self.assertEqual(self.open("../../../etc/passwd:1")[0], "github")


if __name__ == "__main__":
    unittest.main()
