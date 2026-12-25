"""Find, reuse and stop the running review list. Never touches a program that is not the list."""
from __future__ import annotations

import http.client
import json
import os
import signal
import socket
import subprocess
import time
from pathlib import Path

from guides import state_dir, tool_version

APP = "pr-review-guide"
STATUS_PATH = "/api/status"
PORTS_TO_TRY = 20
OLD_STATE = Path("/tmp/prg-serve.json")


class Running:
    """A list that answers on a port."""

    def __init__(self, port: int, pid: int, version: str, minutes: float | None = None) -> None:
        self.port = port
        self.pid = pid
        self.version = version
        self.minutes = minutes


def state_file(port: int) -> Path:
    return state_dir() / f"list-{port}.json"


def read_state(path: Path) -> dict:
    """A state file that is missing, broken or not ours counts as empty."""
    try:
        if path.stat().st_uid != os.getuid():
            return {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_state(port: int) -> None:
    try:
        state_file(port).write_text(json.dumps({"pid": os.getpid(), "port": port}), encoding="utf-8")
    except OSError:
        pass  # The list still works. The next start finds it by asking the port.


def clear_state(port: int) -> None:
    try:
        if read_state(state_file(port)).get("pid") == os.getpid():
            state_file(port).unlink()
    except OSError:
        pass


def taken(port: int) -> bool:
    """Whether any program answers on the port."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except ConnectionRefusedError:
        return False
    except OSError:
        return True


def ask(port: int, path: str) -> dict:
    """A JSON answer from the port. Anything else counts as empty."""
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        if response.status != 200:
            return {}
        data = json.loads(response.read(50_000_000))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, http.client.HTTPException):
        return {}
    finally:
        connection.close()


def find(port: int) -> Running | None:
    """This user's list on the port, from this version or an earlier one.

    A list that was started with another home folder shows other guides, so it is not this one.
    """
    status = ask(port, STATUS_PATH)
    home = str(Path.home())
    if (
        status.get("app") == APP
        and status.get("uid") == os.getuid()
        and status.get("home", home) == home
        and isinstance(status.get("pid"), int)
    ):
        return Running(port, status["pid"], str(status.get("version")), status.get("minutes"))
    # Before version 0.2.0 the list had no status address. All three signs must fit.
    old = read_state(OLD_STATE)
    if (
        old.get("port") == port
        and isinstance(old.get("pid"), int)
        and "serve.py" in command_of(old["pid"])
        and {"reviews", "groups"} <= ask(port, "/api/reviews").keys()
    ):
        return Running(port, old["pid"], "0.1.0")
    return None


def command_of(pid: int) -> str:
    try:
        return subprocess.check_output(["ps", "-p", str(pid), "-o", "command="], text=True, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return ""


def known_ports() -> list[int]:
    ports = []
    try:
        files = list(state_dir().glob("list-*.json"))
    except OSError:
        return []
    for path in files:
        port = read_state(path).get("port")
        if isinstance(port, int) and 0 < port < 65536:
            ports.append(port)
    return sorted(ports)


def parts_of(version: str) -> tuple[int, ...]:
    try:
        return tuple(int(part) for part in version.split("."))
    except ValueError:
        return ()


def older(running: Running) -> bool:
    """Whether the running list comes from an earlier version of the tool than this one."""
    return parts_of(running.version) < parts_of(tool_version())


def stop(running: Running) -> bool:
    """Ask the list to stop, and wait until its port is free."""
    try:
        os.kill(running.pid, signal.SIGTERM)
    except OSError:
        return False
    for _ in range(50):
        if not taken(running.port):
            return True
        time.sleep(0.1)
    return False
