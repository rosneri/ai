#!/usr/bin/env python3
"""Serve a PR review guide over HTTP with hot reload.

Binds to localhost. Injects a reload script into HTML responses.
Reloads open pages when a watched guide file changes.
Stops after 30 minutes by default.

Usage:
  python3 serve.py PATH [--port PORT] [--minutes 30]

PATH is a guide .html file or a directory of guides.
Prints the URL on stdout, then serves until the timeout.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import urlopen

RELOAD_PATH = "/__prg_reload"
RELOAD_SNIPPET = """<script data-prg-reload>
(function () {
  if (window.__prgReload) return;
  window.__prgReload = true;
  var es = new EventSource("/__prg_reload");
  es.onmessage = function (ev) {
    if (ev.data === "reload") location.reload();
  };
})();
</script>
"""


def watch_targets(path: Path) -> tuple[Path, Path, str]:
    path = path.resolve()
    if path.is_file():
        return path.parent, path, path.name
    if path.is_dir():
        files = list_html(path)
        start = "guide.html" if (path / "guide.html").is_file() else (
            files[0].name if files else ""
        )
        return path, path, start
    raise SystemExit(f"Not a file or directory: {path}")


def list_html(root_or_file: Path) -> list[Path]:
    if root_or_file.is_file():
        return [root_or_file]
    return sorted(
        p for p in root_or_file.glob("*.html") if not p.name.endswith(".bak")
    )


def stamp(root_or_file: Path) -> tuple[tuple[str, int, int], ...]:
    out = []
    for p in list_html(root_or_file):
        try:
            st = p.stat()
            out.append((str(p), st.st_mtime_ns, st.st_size))
        except FileNotFoundError:
            out.append((str(p), 0, 0))
    return tuple(out)


def state_path(path: Path) -> Path:
    digest = hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:16]
    return Path("/tmp") / f"prg-serve-{digest}.json"


def reuse_url(path: Path) -> str | None:
    state = state_path(path)
    if not state.is_file():
        return None
    try:
        data = json.loads(state.read_text())
        pid = int(data["pid"])
        url = str(data["url"])
        os.kill(pid, 0)
        with urlopen(url, timeout=1) as resp:
            if resp.status == 200:
                return url
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        return None
    return None


class GuideServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler, root: Path, watch: Path):
        super().__init__(addr, handler)
        self.root = root
        self.watch = watch
        self.clients: list[queue.Queue[str]] = []
        self.clients_lock = threading.Lock()
        self.stopping = threading.Event()

    def add_client(self) -> queue.Queue[str]:
        q: queue.Queue[str] = queue.Queue()
        with self.clients_lock:
            self.clients.append(q)
        return q

    def drop_client(self, q: queue.Queue[str]) -> None:
        with self.clients_lock:
            if q in self.clients:
                self.clients.remove(q)

    def notify(self) -> None:
        with self.clients_lock:
            clients = list(self.clients)
        for q in clients:
            q.put("reload")


class GuideHandler(SimpleHTTPRequestHandler):
    server: GuideServer

    def __init__(self, *args, **kwargs):
        server = args[2]
        super().__init__(*args, directory=str(server.root), **kwargs)

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == RELOAD_PATH:
            self._sse()
            return
        if parsed.path.endswith(".html") or parsed.path in ("", "/"):
            self._html(parsed.path)
            return
        super().do_GET()

    def _safe_file(self, url_path: str) -> Path | None:
        rel = unquote(url_path).lstrip("/")
        if not rel:
            return None
        target = (self.server.root / rel).resolve()
        try:
            target.relative_to(self.server.root)
        except ValueError:
            return None
        if target.is_file():
            return target
        return None

    def _html(self, url_path: str) -> None:
        if url_path in ("", "/"):
            self.send_error(404, "Name a guide HTML file")
            return
        target = self._safe_file(url_path)
        if target is None or target.suffix != ".html":
            self.send_error(404, "Guide not found")
            return
        body = target.read_text(encoding="utf-8")
        if "data-prg-reload" not in body:
            if "</body>" in body:
                body = body.replace("</body>", RELOAD_SNIPPET + "  </body>", 1)
            else:
                body += RELOAD_SNIPPET
        data = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _sse(self) -> None:
        q = self.server.add_client()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        try:
            self.wfile.write(b": connected\n\n")
            self.wfile.flush()
            while not self.server.stopping.is_set():
                try:
                    msg = q.get(timeout=15)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
                    continue
                self.wfile.write(f"data: {msg}\n\n".encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        finally:
            self.server.drop_client(q)


def watch_loop(httpd: GuideServer) -> None:
    last = stamp(httpd.watch)
    while not httpd.stopping.wait(0.4):
        now = stamp(httpd.watch)
        if now == last:
            continue
        time.sleep(0.15)
        last = stamp(httpd.watch)
        httpd.notify()


def stop_later(httpd: GuideServer, seconds: float) -> None:
    if httpd.stopping.wait(seconds):
        return
    httpd.stopping.set()
    httpd.notify()
    threading.Thread(target=httpd.shutdown, daemon=True).start()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", type=Path)
    ap.add_argument("--port", type=int, default=0, help="0 picks a free port")
    ap.add_argument("--minutes", type=float, default=30)
    args = ap.parse_args()

    target = args.path.resolve()
    existing = reuse_url(target)
    if existing:
        print(existing, flush=True)
        print("reusing preview server", file=sys.stderr, flush=True)
        return 0

    root, watch, start = watch_targets(target)
    if not start:
        print("No HTML guide to serve.", file=sys.stderr)
        return 1

    httpd = GuideServer(("127.0.0.1", args.port), GuideHandler, root, watch)
    host, port = httpd.server_address[:2]
    url = f"http://{host}:{port}/{start}"
    state_path(target).write_text(
        json.dumps({"pid": os.getpid(), "url": url, "path": str(target)})
    )
    print(url, flush=True)
    print(f"hot reload on, stops in {args.minutes:g} minutes", file=sys.stderr, flush=True)

    watcher = threading.Thread(target=watch_loop, args=(httpd,), daemon=True)
    watcher.start()
    timer = threading.Thread(
        target=stop_later, args=(httpd, max(args.minutes, 0) * 60), daemon=True
    )
    timer.start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.stopping.set()
        httpd.server_close()
        state = state_path(target)
        if state.is_file():
            try:
                data = json.loads(state.read_text())
                if data.get("pid") == os.getpid():
                    state.unlink()
            except (OSError, json.JSONDecodeError):
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
