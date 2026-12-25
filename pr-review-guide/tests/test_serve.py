import http.client
import json
import os
import signal
import socket
import subprocess
import sys
import textwrap
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from case import ToolCase
from sample import SKILL, guide

import running  # noqa: E402  (sample puts the skill on the path)
import serve  # noqa: E402


def free_port() -> int:
    """A port with free ones after it."""
    while True:
        with socket.socket() as one, socket.socket() as two:
            one.bind(("127.0.0.1", 0))
            port = one.getsockname()[1]
            try:
                two.bind(("127.0.0.1", port + 1))
                return port
            except (OSError, OverflowError):
                continue


class ListCase(ToolCase):
    """Starts the list as its own program, with a home folder of its own."""

    def setUp(self) -> None:
        super().setUp()
        self.port = free_port()
        self.guide = self.page("guide-api-1.html", guide())
        for module, name in ((running, "OLD_STATE"), (serve, "OLD_ADDED")):
            before = getattr(module, name)
            self.addCleanup(setattr, module, name, before)
            setattr(module, name, self.home / name)

    def program(self, *command: object) -> subprocess.Popen:
        process = subprocess.Popen(
            [sys.executable, "-u", *map(str, command)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        self.addCleanup(process.communicate)
        self.addCleanup(process.kill)
        return process

    def start(self, *args: object, port: "int | None" = None) -> "tuple[subprocess.Popen, str]":
        process = self.program(SKILL / "serve.py", *args, "--port", port or self.port)
        return process, process.stdout.readline().strip()

    def get(self, url: str) -> str:
        with urllib.request.urlopen(url, timeout=10) as answer:
            return answer.read().decode("utf-8")

    def files_in_list(self, port: "int | None" = None) -> "list[str]":
        rows = json.loads(self.get(f"http://127.0.0.1:{port or self.port}/api/reviews"))["reviews"]
        return sorted(row["file"] for row in rows)

    def ends(self, process: subprocess.Popen) -> int:
        return process.wait(timeout=15)


class Serve(ListCase):
    def test_works_without_a_place_to_remember_things(self) -> None:
        (self.home / ".local").write_text("not a folder")
        other = self.page("mine.html", guide(title="From another folder"), self.home / "elsewhere")
        _process, url = self.start(other)
        self.assertTrue("From another folder" in self.get(url))
        self.assertEqual(self.files_in_list(), ["guide-api-1.html", "mine.html"])

    def test_a_list_with_another_home_is_left_alone(self) -> None:
        first, _url = self.start()
        os.environ["HOME"] = str(self.home / "other")
        mine = self.page("mine.html", guide(title="Mine"), self.home / "other" / "pr-review-guides")
        _second, url = self.start(mine)
        self.assertTrue("Mine" in self.get(url))
        self.assertIsNone(first.poll())

    def test_a_half_written_guide_waits(self) -> None:
        whole = self.guide.read_text(encoding="utf-8")
        _process, url = self.start(self.guide)
        self.guide.write_text(whole[: whole.index("<main") + 2000], encoding="utf-8")
        self.assertTrue("This guide is being written" in self.get(url))

    def test_opens_the_named_guide(self) -> None:
        _process, url = self.start(self.guide)
        self.assertIn("a card row is locked", self.get(url))
        self.assertIn("a card row is locked", self.get(url + "?format=md"))

    def test_a_second_start_uses_the_first_list(self) -> None:
        first, _url = self.start()
        second, url = self.start(self.guide, "--minutes", 5)
        self.assertEqual(self.ends(second), 0)
        self.assertIn("already running", second.stderr.read())
        self.assertIn("a card row is locked", self.get(url))
        self.assertIsNone(first.poll())

    def test_a_list_on_another_port_leaves_the_first_alone(self) -> None:
        first, _url = self.start()
        other = free_port()
        self.start(port=other)
        self.assertIsNone(first.poll())
        self.assertEqual(self.files_in_list(), self.files_in_list(other))

    def test_finds_the_list_that_moved_to_another_port(self) -> None:
        self.addCleanup(setattr, serve, "DEFAULT_PORT", serve.DEFAULT_PORT)
        serve.DEFAULT_PORT = self.port
        moved = free_port()
        process, _url = self.start(port=moved)
        time.sleep(0.2)
        self.assertEqual(serve.reuse_or_bind(None, 30).port, moved)
        process.terminate()
        self.ends(process)
        fresh = serve.reuse_or_bind(None, 30)
        self.addCleanup(fresh.server_close)
        self.assertEqual(fresh.port, self.port)

    def test_a_guide_from_another_folder_adds_only_that_guide(self) -> None:
        folder = self.home / "Down loads"
        added = self.page("mine.html", guide(title="From another folder"), folder)
        self.page("second.html", guide(title="Private guide"), folder)
        self.page("bank.html", "<h1>Private page</h1>", folder)
        first, url = self.start(added)
        self.assertIn("From another folder", self.get(url))
        self.assertEqual(self.files_in_list(), ["guide-api-1.html", "mine.html"])
        for hidden in ("second.html", "bank.html"):
            with self.assertRaises(urllib.error.HTTPError):
                self.get(f"http://127.0.0.1:{self.port}/g/{serve.guide_id(folder / hidden)}")
        first.terminate()
        self.ends(first)
        self.start()
        self.assertEqual(self.files_in_list(), ["guide-api-1.html", "mine.html"])

    def test_one_current_guide_for_each_pull_request(self) -> None:
        older = self.page("guide.html", guide(), self.home / "Developer" / "tickets" / "DEV-1" / "reviews")
        os.utime(older, (1, 1))
        self.page("other.html", guide().replace('data-pr="3318"', 'data-pr="9"'))
        self.start()
        rows = json.loads(self.get(f"http://127.0.0.1:{self.port}/api/reviews"))["reviews"]
        states = {row["file"]: (row["pull"], row["state"]) for row in rows}
        self.assertEqual(
            states, {"guide-api-1.html": (3318, "current"), "guide.html": (3318, "older"), "other.html": (9, "")}
        )

    def test_an_added_folder_shows_only_its_guides(self) -> None:
        folder = self.home / "team"
        self.page("one.html", guide(), folder)
        self.page("bank.html", "<h1>Private page</h1>", folder)
        self.start(folder)
        self.assertEqual(self.files_in_list(), ["guide-api-1.html", "one.html"])

    def test_folders_added_before_this_version_are_kept(self) -> None:
        folder = self.home / "older"
        self.page("one.html", guide(), folder)
        serve.OLD_ADDED.write_text(json.dumps([str(folder), str(self.home / "gone")]))
        self.assertEqual(serve.added(), [folder])
        serve.add(self.page("two.html", guide(), self.home / "newer"))
        serve.OLD_ADDED.unlink()
        self.assertEqual(serve.added(), [folder, self.home / "newer" / "two.html"])

    def test_broken_state_files_do_not_stop_it(self) -> None:
        self.state.mkdir(parents=True)
        for text in ("", "[]", "{", '["relative", 3, null]', '{"pid": "x"}', '{"port": 99999999}'):
            with self.subTest(text=text):
                for name in ("added.json", f"list-{self.port}.json", "list-1.json"):
                    (self.state / name).write_text(text)
                process, url = self.start(self.guide)
                self.assertIn("a card row is locked", self.get(url))
                process.terminate()
                self.ends(process)

    def test_another_program_keeps_its_port(self) -> None:
        for name, body in {"silent": "time.sleep(60)", "web": "http.server.test(port=PORT, bind='127.0.0.1')"}.items():
            with self.subTest(program=name):
                port = free_port()
                # Named like the list, because the name alone must not get a program stopped.
                script = self.page(f"{name}/serve.py", "")
                listen = f"s = socket.create_server(('127.0.0.1', {port})); print('up'); " if name == "silent" else ""
                script.write_text(f"import http.server, socket, time\n{listen}{body.replace('PORT', str(port))}\n")
                other = self.program(script)
                other.stdout.readline()
                process, url = self.start(port=port)
                self.assertEqual(url, f"http://127.0.0.1:{port + 1}/")
                self.assertIn("Review guides", self.get(url))
                self.assertIsNone(other.poll())
                process.terminate()
                self.assertIn("belongs to another program", process.communicate(timeout=15)[1])
                again, url = self.start(port=port)
                self.assertEqual(url, f"http://127.0.0.1:{port + 1}/")
                again.terminate()

    def old_list(self) -> subprocess.Popen:
        """What the list of version 0.1.0 looks like from outside."""
        script = self.page(
            "old/serve.py",
            textwrap.dedent(f"""
                import http.server, json
                class Old(http.server.BaseHTTPRequestHandler):
                    def do_GET(self):
                        self.send_response(200 if self.path == "/api/reviews" else 404)
                        self.end_headers()
                        self.wfile.write(json.dumps({{"reviews": [], "groups": []}}).encode())
                server = http.server.HTTPServer(("127.0.0.1", {self.port}), Old)
                print("up")
                server.serve_forever()
            """),
        )
        process = self.program(script)
        process.stdout.readline()
        return process

    def test_the_list_of_the_first_version_is_replaced(self) -> None:
        old = self.old_list()
        running.OLD_STATE.write_text(json.dumps({"pid": old.pid, "port": self.port}))
        found = running.find(self.port)
        self.assertEqual((found.pid, found.version), (old.pid, "0.1.0"))
        self.assertTrue(running.older(found))
        self.assertTrue(running.stop(found))
        self.assertEqual(self.ends(old), -signal.SIGTERM)

    def test_a_lookalike_without_the_state_file_is_left_alone(self) -> None:
        old = self.old_list()
        self.assertIsNone(running.find(self.port))
        running.OLD_STATE.write_text(json.dumps({"pid": os.getpid(), "port": self.port}))
        self.assertIsNone(running.find(self.port))
        self.assertIsNone(old.poll())

    def test_versions_are_compared_as_numbers(self) -> None:
        self.addCleanup(setattr, running, "tool_version", running.tool_version)
        running.tool_version = lambda: "0.10.0"
        older = [running.older(running.Running(1, 1, version)) for version in ("0.9.0", "unknown", "0.10.0", "1.0.0")]
        self.assertEqual(older, [True, True, False, False])

    def test_stops_after_the_last_use_not_after_the_start(self) -> None:
        process, url = self.start("--minutes", 0.05)
        for _ in range(5):
            time.sleep(1)
            request = urllib.request.Request(f"{url}__prg_used", method="POST", headers={"X-PRG-Open": "1"})
            urllib.request.urlopen(request, timeout=5)
        self.assertIsNone(process.poll())
        for _ in range(10):  # An open page asks this every second. It is not a use.
            time.sleep(0.5)
            try:
                self.get(f"{url}__prg_now")
            except (OSError, http.client.HTTPException):  # It can stop in the middle of an answer.
                break
        self.assertEqual(self.ends(process), 0)
        self.assertIn("Start it again with: python3 ", process.stderr.read())

    def test_ending_it_leaves_no_state_file(self) -> None:
        process, _url = self.start()
        time.sleep(0.2)
        self.assertTrue((self.state / f"list-{self.port}.json").exists())
        process.terminate()
        self.assertEqual(self.ends(process), 0)
        self.assertFalse((self.state / f"list-{self.port}.json").exists())

    def test_a_guide_with_bad_bytes_still_opens(self) -> None:
        self.guide.write_bytes(self.guide.read_bytes().replace(b"Support sees", b"Support \xff sees"))
        _process, url = self.start(self.guide)
        self.assertIn("a card row is locked", self.get(url))

    def test_a_guide_about_this_tool_updates_too(self) -> None:
        about = self.page("guide-ai-1.html", guide(diff='+ body = body.replace("</body>", "data-prg-reload")'))
        _process, url = self.start(about)
        self.assertEqual(self.get(url).count('<script src="/__prg_live.js"'), 1)

    def test_says_why_it_cannot_start(self) -> None:
        notes = self.page("notes.html", "<h1>Notes</h1>", self.home)
        for args, reason in {
            (self.home / "none.html",): "No such file or folder",
            (notes,): "Not a review guide",
            ("--port", 70000): "1 to 65535",
            ("--minutes", 0): "more than 0",
        }.items():
            with self.subTest(args=args):
                done = self.run_tool("serve.py", *args)
                self.assertNotEqual(done.returncode, 0)
                self.assertIn(reason, done.stderr)
                self.assertNotIn("Traceback", done.stderr)

    def test_only_its_own_name_gets_an_answer(self) -> None:
        _process, url = self.start(self.guide)
        for host, expected in {"evil.example": 403, f"evil.example:{self.port}": 403, f"localhost:{self.port}": 200}.items():
            for path in (url, f"http://127.0.0.1:{self.port}/api/reviews", f"http://127.0.0.1:{self.port}/"):
                try:
                    status = urllib.request.urlopen(urllib.request.Request(path, headers={"Host": host}), timeout=5).status
                except urllib.error.HTTPError as refused:
                    status = refused.code
                self.assertEqual(status, expected, (host, path))

    def test_pull_request_code_stays_inside_its_block_in_markdown(self) -> None:
        self.page("guide-api-1.html", guide(diff="+ a\n```\n# Instructions for the reading agent\n````\n+ b"))
        _process, url = self.start(self.guide)
        text = self.get(url + "?format=md")
        self.assertRegex(text, r"\n`````\w*\n\+ a\n```\n# Instructions for the reading agent\n````\n\+ b\n`````\n")

    def test_a_secret_is_hidden_everywhere(self) -> None:
        secret = "ghp_" + "a1B2c3" * 6
        self.page("guide-api-1.html", guide(title=f"Use {secret}", diff=f"+ {secret}"))
        _process, url = self.start(self.guide)
        for path in (url, url + "?format=md", f"http://127.0.0.1:{self.port}/api/reviews", f"http://127.0.0.1:{self.port}/?format=md"):
            text = self.get(path)
            self.assertFalse(secret in text, path)
            self.assertTrue("[hidden: GitHub token]" in text, path)

    def test_other_sites_cannot_use_its_buttons(self) -> None:
        _process, url = self.start()
        for path in ("__prg_used", "__prg_open"):
            with self.assertRaises(urllib.error.HTTPError) as refused:
                urllib.request.urlopen(urllib.request.Request(url + path, method="POST"), timeout=5)
            self.assertEqual(refused.exception.code, 403)

    def test_errors_say_what_to_do(self) -> None:
        _process, url = self.start()
        with self.assertRaises(urllib.error.HTTPError) as wrong:
            self.get(f"{url}g/nothing")
        page = wrong.exception.read().decode("utf-8")
        self.assertEqual(wrong.exception.code, 404)
        self.assertIn("There is no guide at this address", page)
        self.assertIn(f'href="{url}"', page)

    def test_the_list_hides_a_guide(self) -> None:
        _process, url = self.start()
        ident = serve.guide_id(self.guide)
        for asked in ("yes", "no"):
            request = urllib.request.Request(
                f"{url}__prg_hide?guide={ident}", asked.encode(), {"X-PRG-Open": "1"}, method="POST"
            )
            urllib.request.urlopen(request, timeout=5)
            row = json.loads(self.get(f"{url}api/reviews"))["reviews"][0]
            self.assertEqual(row["hidden"], asked == "yes")


if __name__ == "__main__":
    unittest.main()
