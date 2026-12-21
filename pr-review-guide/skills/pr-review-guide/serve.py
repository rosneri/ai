#!/usr/bin/env python3
"""Serve every local PR review guide from one localhost catalog.

The catalog lists guides newest first, with search. A new review file appears
without a restart. Open guide pages hot-reload when that file changes.

Usage:
  python3 serve.py [PATH] [--port PORT] [--minutes 30]

PATH is optional. When it names a guide, the printed URL opens that guide.
A running catalog is reused. Binds to 127.0.0.1 on port 8765.
Stops after 30 minutes by default.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

DEFAULT_PORT = 8765
STATE_PATH = Path("/tmp/prg-serve.json")
EXTRA_PATH = Path("/tmp/prg-serve-roots.json")
RELOAD_PATH = "/__prg_reload"
DISCONNECT = (ConnectionResetError, BrokenPipeError, ConnectionAbortedError)
TITLE_RE = re.compile(r"<h1[^>]*>(.*?)</h1>", re.S | re.I)
META_RE = re.compile(r'<div class="meta">(.*?)</div>', re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")

INDEX_HTML = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Review guides</title>
    <script>
      (function () {
        var t = localStorage.getItem("prg-theme");
        if (t) document.documentElement.dataset.theme = t;
      })();
    </script>
    <style>
      :root {
        --bg: #0d1117;
        --fg: #e6edf3;
        --mute: #8b949e;
        --line: #30363d;
        --card: #161b22;
        --accent: #58a6ff;
        --lo: #56d364;
      }
      :root[data-theme="light"] {
        --bg: #fff;
        --fg: #1f2328;
        --mute: #656d76;
        --line: #d0d7de;
        --card: #f6f8fa;
        --accent: #0969da;
        --lo: #1a7f37;
      }
      * { box-sizing: border-box; }
      body {
        margin: 0;
        background: var(--bg);
        color: var(--fg);
        font: 15px/1.5 system-ui, sans-serif;
      }
      main { max-width: 920px; margin: 0 auto; padding: 28px 20px 64px; }
      h1 { font-size: 28px; margin: 0 0 6px; }
      .lead { color: var(--mute); margin: 0 0 22px; }
      .prompt, .row {
        background: var(--card);
        border: 1px solid var(--line);
        border-radius: 10px;
      }
      .prompt { padding: 14px 16px; margin-bottom: 18px; }
      .prompt h2 { font-size: 15px; margin: 0 0 6px; }
      .prompt p { color: var(--mute); margin: 0 0 10px; }
      pre {
        margin: 0 0 10px;
        white-space: pre-wrap;
        font: 13px/1.45 ui-monospace, SFMono-Regular, Menlo, monospace;
      }
      button, .open {
        font: inherit;
        color: var(--fg);
        background: transparent;
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 6px 10px;
        cursor: pointer;
        text-decoration: none;
      }
      button:hover, .open:hover { border-color: var(--accent); }
      button.copied { color: var(--lo); border-color: var(--lo); }
      .bar { display: flex; gap: 10px; align-items: center; margin-bottom: 12px; }
      #q {
        flex: 1;
        font: inherit;
        color: var(--fg);
        background: var(--card);
        border: 1px solid var(--line);
        border-radius: 8px;
        padding: 8px 10px;
      }
      #count { color: var(--mute); white-space: nowrap; }
      #list { display: grid; gap: 8px; }
      .row { padding: 12px 14px; display: grid; gap: 4px; }
      .row a.title { color: var(--fg); font-weight: 650; text-decoration: none; }
      .row a.title:hover { color: var(--accent); }
      .meta, .empty { color: var(--mute); font-size: 13px; }
      .actions { display: flex; gap: 8px; margin-top: 8px; }
      .empty { padding: 18px 2px; }
    </style>
  </head>
  <body>
    <main>
      <h1>Review guides</h1>
      <p class="lead">Newest first. Search by title, ticket, repo, or file name.</p>
      <section class="prompt">
        <h2>New review</h2>
        <p>Copy this, replace the last line with what to review, and paste it to the AI.</p>
        <pre id="newprompt">Write a review guide for:

WHAT</pre>
        <button type="button" id="copynew">Copy prompt</button>
      </section>
      <div class="bar">
        <input id="q" type="search" placeholder="Search reviews" autocomplete="off" />
        <span id="count"></span>
      </div>
      <div id="list"></div>
    </main>
    <script>
      var reviews = [];
      var q = document.getElementById("q");
      var list = document.getElementById("list");
      var count = document.getElementById("count");

      function ago(ms) {
        var s = Math.max(0, (Date.now() - ms) / 1000);
        if (s < 45) return "just now";
        if (s < 3600) return Math.round(s / 60) + " min ago";
        if (s < 86400) return Math.round(s / 3600) + " h ago";
        if (s < 86400 * 14) return Math.round(s / 86400) + " d ago";
        return new Date(ms).toLocaleString();
      }

      function rereview(item) {
        return (
          "Re-review this existing review guide. Keep the current guide and cover only what is new, unless I ask to redo it from scratch.\\n\\n" +
          "Guide: " + item.path + "\\n" +
          "Title: " + item.title + "\\n\\n" +
          "What I want reviewed:\\n\\n" +
          "WHAT"
        );
      }

      function copyText(text, button) {
        function done() {
          button.textContent = "Copied";
          button.classList.add("copied");
        }
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(text).then(done);
          return;
        }
        var area = document.createElement("textarea");
        area.value = text;
        document.body.appendChild(area);
        area.select();
        document.execCommand("copy");
        area.remove();
        done();
      }

      function matches(item, needle) {
        if (!needle) return true;
        return item.search.indexOf(needle) !== -1;
      }

      function render() {
        var needle = q.value.trim().toLowerCase();
        var shown = reviews.filter(function (item) { return matches(item, needle); });
        count.textContent = shown.length + " of " + reviews.length;
        if (!reviews.length) {
          list.innerHTML = '<p class="empty">No review guides yet.</p>';
          return;
        }
        if (!shown.length) {
          list.innerHTML = '<p class="empty">No reviews match that search.</p>';
          return;
        }
        list.innerHTML = shown.map(function (item) {
          return (
            '<article class="row">' +
              '<a class="title" href="' + item.url + '">' + escapeHtml(item.title) + "</a>" +
              '<div class="meta">' + escapeHtml(item.where) + " · " + escapeHtml(item.file) +
                " · " + ago(item.mtime) + "</div>" +
              '<div class="actions">' +
                '<a class="open" href="' + item.url + '">Open</a>' +
                '<button type="button" data-copy="' + item.id + '">Copy re-review prompt</button>' +
              "</div>" +
            "</article>"
          );
        }).join("");
      }

      function escapeHtml(value) {
        return String(value).replace(/[&<>"']/g, function (ch) {
          return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch];
        });
      }

      function load() {
        return fetch("/api/reviews", { cache: "no-store" })
          .then(function (res) { return res.json(); })
          .then(function (data) {
            reviews = data.reviews || [];
            render();
          });
      }

      document.getElementById("copynew").addEventListener("click", function () {
        copyText(document.getElementById("newprompt").textContent, this);
      });
      list.addEventListener("click", function (ev) {
        var button = ev.target.closest("button[data-copy]");
        if (!button) return;
        var item = reviews.find(function (row) { return row.id === button.dataset.copy; });
        if (item) copyText(rereview(item), button);
      });
      q.addEventListener("input", render);
      document.addEventListener("keydown", function (ev) {
        if (ev.key === "/" && document.activeElement !== q) {
          ev.preventDefault();
          q.focus();
        }
      });

      load();
      var es = new EventSource("/__prg_reload");
      es.onmessage = function (ev) {
        if (ev.data === "catalog") load();
      };
    </script>
  </body>
</html>
"""

HOME_LINK = """<a data-prg-home href="/" style="position:fixed;top:12px;right:12px;z-index:50;font:13px/1 system-ui,sans-serif;padding:7px 10px;border:1px solid var(--line,#30363d);border-radius:8px;background:var(--card,#161b22);color:var(--fg,#e6edf3);text-decoration:none">All reviews</a>
"""


def plain(fragment: str) -> str:
    text = TAG_RE.sub("", fragment)
    return html.unescape(re.sub(r"\s+", " ", text)).strip()


def guide_id(path: Path) -> str:
    return hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:16]


def default_roots() -> list[Path]:
    home = Path.home()
    roots: list[Path] = []
    guides = home / "pr-review-guides"
    if guides.is_dir():
        roots.append(guides)
    tickets = home / "Developer" / "tickets"
    if tickets.is_dir():
        roots.extend(sorted(p for p in tickets.glob("*/reviews") if p.is_dir()))
    return roots


def extra_roots() -> list[Path]:
    if not EXTRA_PATH.is_file():
        return []
    try:
        data = json.loads(EXTRA_PATH.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    roots = []
    for item in data if isinstance(data, list) else []:
        path = Path(str(item)).expanduser()
        if path.is_dir():
            roots.append(path.resolve())
    return roots


def remember_root(path: Path) -> None:
    root = path.resolve()
    if root.is_file():
        root = root.parent
    known = {p.resolve() for p in default_roots() + extra_roots()}
    if root in known:
        return
    extras = [str(p) for p in extra_roots()]
    extras.append(str(root))
    EXTRA_PATH.write_text(json.dumps(extras))


def review_files() -> list[Path]:
    seen: set[Path] = set()
    files: list[Path] = []
    for root in default_roots() + extra_roots():
        if not root.is_dir():
            continue
        for path in root.glob("*.html"):
            if path.name.endswith(".bak") or path.name.startswith("."):
                continue
            resolved = path.resolve()
            if resolved in seen or not resolved.is_file():
                continue
            seen.add(resolved)
            files.append(resolved)
    return files


def where_of(path: Path) -> str:
    parts = path.parts
    if "tickets" in parts:
        idx = parts.index("tickets")
        if idx + 1 < len(parts):
            return parts[idx + 1]
    return path.parent.name


def describe(path: Path) -> dict:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        stat = path.stat()
    except OSError:
        text = ""
        stat = None
    title_match = TITLE_RE.search(text)
    title = plain(title_match.group(1)) if title_match else path.stem
    meta_match = META_RE.search(text)
    meta = plain(meta_match.group(1)) if meta_match else ""
    where = where_of(path)
    mtime = int(stat.st_mtime * 1000) if stat else 0
    ident = guide_id(path)
    search = " ".join([title, where, path.name, str(path), meta]).lower()
    return {
        "id": ident,
        "title": title or path.stem,
        "file": path.name,
        "path": str(path),
        "where": where,
        "meta": meta,
        "mtime": mtime,
        "url": f"/g/{ident}",
        "search": search,
    }


def catalog() -> list[dict]:
    rows = [describe(path) for path in review_files()]
    rows.sort(key=lambda row: (-row["mtime"], row["title"].lower(), row["file"]))
    return rows


def find_guide(ident: str) -> Path | None:
    for path in review_files():
        if guide_id(path) == ident:
            return path
    return None


def stamp() -> tuple[tuple[str, int, int], ...]:
    out = []
    for path in review_files():
        try:
            st = path.stat()
            out.append((str(path), st.st_mtime_ns, st.st_size))
        except FileNotFoundError:
            out.append((str(path), 0, 0))
    return tuple(out)


def pid_command(pid: int) -> str:
    try:
        out = subprocess.check_output(
            ["ps", "-p", str(pid), "-o", "command="], text=True
        )
        return out.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def is_our_server(pid: int) -> bool:
    return "serve.py" in pid_command(pid)


def listener_pids(port: int) -> list[int]:
    try:
        out = subprocess.check_output(
            ["lsof", "-nP", f"-iTCP:{port}", "-sTCP:LISTEN", "-t"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except (OSError, subprocess.CalledProcessError):
        return []
    pids = []
    for line in out.splitlines():
        try:
            pids.append(int(line.strip()))
        except ValueError:
            continue
    return pids


def stop_pid(pid: int) -> None:
    if pid <= 0 or pid == os.getpid():
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return
    for _ in range(20):
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.1)
    try:
        os.kill(pid, signal.SIGKILL)
    except OSError:
        pass


def stop_existing(port: int) -> None:
    pids: set[int] = set()
    if STATE_PATH.is_file():
        try:
            data = json.loads(STATE_PATH.read_text())
            pids.add(int(data["pid"]))
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            pass
    for old in Path("/tmp").glob("prg-serve-*.json"):
        try:
            data = json.loads(old.read_text())
            pids.add(int(data["pid"]))
        except (OSError, ValueError, KeyError, json.JSONDecodeError):
            pass
        try:
            old.unlink()
        except OSError:
            pass
    for pid in listener_pids(port):
        pids.add(pid)
    for pid in pids:
        if is_our_server(pid):
            stop_pid(pid)
    leftover = [pid for pid in listener_pids(port) if pid != os.getpid()]
    if leftover:
        raise SystemExit(
            f"Port {port} is in use by pid {leftover[0]}, which is not the guide preview."
        )


def catalog_alive(port: int) -> str | None:
    if not STATE_PATH.is_file():
        return None
    try:
        data = json.loads(STATE_PATH.read_text())
        pid = int(data["pid"])
    except (OSError, ValueError, KeyError, json.JSONDecodeError):
        return None
    if not is_our_server(pid) or pid not in listener_pids(port):
        return None
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/api/reviews", timeout=1
        ) as res:
            if res.status != 200:
                return None
    except (urllib.error.URLError, TimeoutError, OSError):
        return None
    return f"http://127.0.0.1:{port}/"


class GuideServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler):
        super().__init__(addr, handler)
        self.clients: list[tuple[queue.Queue[str], str]] = []
        self.clients_lock = threading.Lock()
        self.stopping = threading.Event()

    def add_client(self, channel: str) -> queue.Queue[str]:
        q: queue.Queue[str] = queue.Queue()
        with self.clients_lock:
            self.clients.append((q, channel))
        return q

    def drop_client(self, q: queue.Queue[str]) -> None:
        with self.clients_lock:
            self.clients = [item for item in self.clients if item[0] is not q]

    def notify(self, message: str, channel: str | None = None) -> None:
        with self.clients_lock:
            clients = list(self.clients)
        for q, client_channel in clients:
            if channel is None or client_channel == channel:
                q.put(message)

    def handle_error(self, request, client_address) -> None:
        err = sys.exc_info()[1]
        if isinstance(err, DISCONNECT):
            return
        super().handle_error(request, client_address)


class GuideHandler(BaseHTTPRequestHandler):
    server: GuideServer

    def handle(self) -> None:
        try:
            super().handle()
        except DISCONNECT:
            return

    def log_message(self, fmt: str, *args) -> None:
        msg = fmt % args
        if "favicon.ico" in msg:
            return
        sys.stderr.write("%s - %s\n" % (self.address_string(), msg))

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if path == RELOAD_PATH:
            self._sse(parsed.query)
            return
        if path in ("", "/"):
            self._send(200, "text/html; charset=utf-8", INDEX_HTML.encode())
            return
        if path == "/api/reviews":
            body = json.dumps({"reviews": catalog()}).encode()
            self._send(200, "application/json; charset=utf-8", body)
            return
        if path.startswith("/g/"):
            self._guide(path[3:])
            return
        self.send_error(404, "Not found")

    def _send(self, status: int, content_type: str, data: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _guide(self, ident: str) -> None:
        target = find_guide(ident)
        if target is None:
            self.send_error(404, "Guide not found")
            return
        body = target.read_text(encoding="utf-8")
        snippet = (
            HOME_LINK
            + "<script data-prg-reload>\n"
            + "(function () {\n"
            + "  if (window.__prgReload) return;\n"
            + "  window.__prgReload = true;\n"
            + f"  var id = {json.dumps(ident)};\n"
            + '  var es = new EventSource("/__prg_reload?guide=" + id);\n'
            + "  es.onmessage = function (ev) {\n"
            + '    if (ev.data === "reload") location.reload();\n'
            + "  };\n"
            + "})();\n"
            + "</script>\n"
        )
        if "data-prg-reload" not in body:
            if "</body>" in body:
                body = body.replace("</body>", snippet + "  </body>", 1)
            else:
                body += snippet
        self._send(200, "text/html; charset=utf-8", body.encode("utf-8"))

    def _sse(self, query: str) -> None:
        channel = "catalog"
        if query.startswith("guide="):
            channel = query.split("=", 1)[1]
        q = self.server.add_client(channel)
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
        except DISCONNECT:
            pass
        except OSError:
            pass
        finally:
            self.server.drop_client(q)


def watch_loop(httpd: GuideServer) -> None:
    last = {path: meta for path, *meta in ((row[0], row[1], row[2]) for row in stamp())}
    while not httpd.stopping.wait(0.4):
        now_rows = stamp()
        now = {path: (mtime, size) for path, mtime, size in now_rows}
        if now == last:
            continue
        time.sleep(0.15)
        now_rows = stamp()
        now = {path: (mtime, size) for path, mtime, size in now_rows}
        changed = [
            path for path, meta in now.items() if last.get(path) != meta
        ]
        last = now
        httpd.notify("catalog", "catalog")
        for path in changed:
            httpd.notify("reload", guide_id(Path(path)))


def stop_later(httpd: GuideServer, seconds: float) -> None:
    if httpd.stopping.wait(seconds):
        return
    httpd.stopping.set()
    httpd.notify("reload")
    threading.Thread(target=httpd.shutdown, daemon=True).start()


def open_url(port: int, target: Path | None) -> str:
    base = f"http://127.0.0.1:{port}/"
    if target is None:
        return base
    path = target.resolve()
    if path.is_dir():
        return base
    if path.is_file() and path.suffix == ".html":
        remember_root(path)
        return base + "g/" + guide_id(path)
    raise SystemExit(f"Not a guide HTML file or directory: {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?", type=Path)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--minutes", type=float, default=30)
    args = ap.parse_args()

    target = args.path.resolve() if args.path else None
    if target is not None and target.is_dir():
        remember_root(target)

    live = catalog_alive(args.port)
    if live:
        url = open_url(args.port, target)
        print(url, flush=True)
        return 0

    url = open_url(args.port, target)
    stop_existing(args.port)
    httpd = GuideServer(("127.0.0.1", args.port), GuideHandler)
    STATE_PATH.write_text(
        json.dumps(
            {
                "pid": os.getpid(),
                "url": f"http://127.0.0.1:{args.port}/",
                "port": args.port,
                "catalog": True,
            }
        )
    )
    print(url, flush=True)
    print(
        f"catalog on port {args.port}, hot reload on, stops in {args.minutes:g} minutes",
        file=sys.stderr,
        flush=True,
    )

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
        if STATE_PATH.is_file():
            try:
                data = json.loads(STATE_PATH.read_text())
                if data.get("pid") == os.getpid():
                    STATE_PATH.unlink()
            except (OSError, json.JSONDecodeError):
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
