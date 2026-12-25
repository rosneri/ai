"""Facts about a pull request, from git and GitHub. Nothing here is written by a model."""
from __future__ import annotations

import datetime
import fnmatch
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import changes
from guides import state_dir
from identity import NAME
from source import NoCode, clean, git, rows_of


class NoFacts(Exception):
    """The pull request cannot be read. The message says why, for the user."""


HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", re.M)
PULL_URL = re.compile(rf"(?:https?://)?github\.com/({NAME})/pull/(\d+)")
REMOTE = re.compile(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$")
FORMAT = 2

GENERATED = (
    "package-lock.json yarn.lock pnpm-lock.yaml bun.lock bun.lockb npm-shrinkwrap.json Cargo.lock poetry.lock uv.lock "
    "Pipfile.lock Gemfile.lock composer.lock go.sum flake.lock Podfile.lock packages.lock.json gradle.lockfile "
    "*.min.js *.min.css *.map *.snap *.pb.go *_pb2.py *_pb2.pyi *_pb2_grpc.py *.g.dart *.freezed.dart *.generated.* "
    "*.gen.go *.gen.ts *.designer.cs"
).split()
GENERATED_FOLDERS = {"node_modules", "dist", "vendor", "__generated__", "generated", "__snapshots__", ".yarn"}
GENERATED_MARK = re.compile(r"@generated|do not edit|automatically generated|auto-generated", re.I)
TEST_FOLDERS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "__mocks__", "fixtures", "testdata"}
TEST_NAMES = "*.test.* *.spec.* *_test.* *_spec.* test_*.py *Test.java *Tests.java *Test.kt *Tests.cs *Test.php conftest.py".split()
OTHER_ENDINGS = set(
    ".md .mdx .rst .txt .adoc .json .jsonc .json5 .yml .yaml .toml .ini .cfg .conf .env .lock .xml .svg .png .jpg "
    ".jpeg .gif .webp .ico .pdf .csv .properties .editorconfig .gitignore .gitattributes .dockerignore".split()
)


def fits(path: str, pattern: str) -> bool:
    """A pattern of .gitattributes: one without a slash is for the file name."""
    if pattern.endswith("/**"):
        return path.startswith(pattern[:-2])
    return fnmatch.fnmatch(path if "/" in pattern else path.rsplit("/", 1)[-1], pattern)


def made_by_machine(folder: str, head: str) -> list[str]:
    """The files that the repository itself calls generated, in .gitattributes."""
    try:
        lines = git(folder, "cat-file", "blob", f"{head}:.gitattributes").splitlines()
    except NoCode:
        return []
    marked = [line.split() for line in lines if not line.startswith("#")]
    return [one[0].strip("/") for one in marked if {"linguist-generated", "linguist-generated=true"} & set(one[1:])]


def kind_of(path: str, text: str = "") -> str:
    """source, tests, generated or other (settings, documents, pictures)."""
    parts = path.split("/")
    name = parts[-1]
    if GENERATED_FOLDERS & set(parts[:-1]) or any(fnmatch.fnmatch(name, one) for one in GENERATED):
        return "generated"
    if GENERATED_MARK.search("\n".join(text.split("\n", 6)[:6])[:2000]) or max(map(len, text.split("\n"))) > 3000:
        return "generated"
    if TEST_FOLDERS & {part.lower() for part in parts[:-1]} or any(fnmatch.fnmatch(name, one) for one in TEST_NAMES):
        return "tests"
    ending = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return "other" if ending in OTHER_ENDINGS or name in ("LICENSE", "CODEOWNERS", "Dockerfile", "Makefile") else "source"


def github(path: str) -> object:
    """An answer from GitHub, read only."""
    try:
        done = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise NoFacts("the GitHub program gh is not installed. Install it from https://cli.github.com") from None
    except subprocess.TimeoutExpired:
        raise NoFacts("GitHub did not answer within a minute") from None
    if done.returncode:
        reason = (done.stderr.strip().splitlines() or ["no reason given"])[-1]
        if "404" in reason:
            reason = "GitHub does not show it to this account. Check the number, or run: gh auth status"
        elif "auth" in reason.lower() or "401" in reason:
            reason = "gh is not signed in. Run: gh auth login"
        raise NoFacts(reason)
    return json.loads(done.stdout)


def github_all(path: str) -> list[dict]:
    """Every page of a list."""
    found: list[dict] = []
    for page in range(1, 31):
        part = github(f"{path}?per_page=100&page={page}")
        if not isinstance(part, list):
            break
        found += part
        if len(part) < 100:
            break
    return found


def repo_of(folder: str) -> str:
    """owner/name of the GitHub repository that a local copy comes from."""
    for remote in ("upstream", "origin"):
        try:
            match = REMOTE.search(git(folder, "remote", "get-url", remote).strip())
        except NoCode:
            continue
        if match:
            return match.group(1)
    return ""


def remotes_of(folder: str) -> dict[str, str]:
    """Remote names by owner/name."""
    found = {}
    try:
        for line in git(folder, "remote", "-v").split("\n"):
            name, _tab, rest = line.partition("\t")
            match = REMOTE.search(rest.rsplit(" ", 1)[0])
            if match:
                found.setdefault(match.group(1).lower(), name)
    except NoCode:
        pass
    return found


def local_copy(repo: str) -> str:
    """The user's own copy of a repository: this folder, or one in the usual places."""
    here = Path.cwd()
    if repo.lower() in remotes_of(str(here)):
        return git(str(here), "rev-parse", "--show-toplevel").strip()
    name = repo.split("/")[1]
    home = Path.home()
    for place in ("Developer/tickets/*", "Developer", "Developer/*", "code", "src", "projects", "work", "repos", "dev"):
        for folder in sorted(home.glob(f"{place}/{name}")):
            if (folder / ".git").exists() and repo.lower() in remotes_of(str(folder)):
                return str(folder)
    return ""


def own_copy(repo: str) -> str:
    """This tool's own copy, for a repository that the user has not on disk."""
    folder = state_dir() / "copies" / repo.lower().replace("/", "--")
    if folder.is_dir():
        return str(folder)
    login = ["-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential"]
    folder.parent.mkdir(exist_ok=True, mode=0o700)
    trial = Path(tempfile.mkdtemp(prefix="new-", dir=folder.parent))
    done = subprocess.run(
        ["git", *login, "clone", "-q", "--bare", "--filter=blob:none", f"https://github.com/{repo}.git", str(trial)],
        capture_output=True,
        text=True,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0"},
    )
    if done.returncode:
        shutil.rmtree(trial, ignore_errors=True)
        raise NoFacts(f"the code of {repo} could not be fetched: {(done.stderr.strip().splitlines() or ['?'])[-1]}")
    for key in login[1::2]:
        git(str(trial), "config", "--add", *key.split("=", 1))
    try:
        trial.rename(folder)
    except OSError:  # Another run was faster.
        shutil.rmtree(trial, ignore_errors=True)
    return str(folder)


def get_files(folder: str, commit: str) -> None:
    """Fetch every file of a commit at once. A copy that this tool made has them only on demand."""
    listed = git(folder, "rev-list", "--objects", "--no-walk", "--missing=print", commit).splitlines()
    missing = [line[1:] for line in listed if line.startswith("?")]
    if missing:
        subprocess.run(
            ["git", "-C", folder, "-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "origin", "--no-tags",
             "--no-write-fetch-head", "--filter=blob:none", "--stdin"],
            input="\n".join(missing), capture_output=True, text=True,
        )  # fmt: skip


def is_own_copy(folder: str) -> bool:
    return Path(folder).parent == state_dir() / "copies"


def has(folder: str, commit: str) -> bool:
    try:
        git(folder, "cat-file", "-e", f"{commit}^{{commit}}")
        return True
    except NoCode:
        return False


def fetch(folder: str, repo: str, *names: str) -> None:
    """Get commits without changing any branch, tag or file of the user's copy."""
    remote = remotes_of(folder).get(repo.lower(), "origin")
    for name in names:
        try:
            git(folder, "fetch", "-q", "--no-tags", "--no-write-fetch-head", remote, name)
        except NoCode:
            pass  # What is missing is reported by whoever needs it.


def shown_lines(folder: str, start: str, head: str, count: int) -> list[list[list[int]]]:
    """For each changed file, the lines that a pull request page shows: the changes and three lines around them."""
    text = git(folder, "diff", "-M", "--no-color", "--no-ext-diff", "--no-textconv", "-U3", start, head)
    parts = re.split(r"^diff --git ", text, flags=re.M)[1:]
    if len(parts) != count:  # A file that became a link is in there twice.
        return []
    spans = [[(int(first), int(size or 1)) for first, size in HUNK.findall(part)] for part in parts]
    return [[[first, first + size - 1] for first, size in one if size] for one in spans]


def files_of(folder: str, start: str, head: str) -> list[dict]:
    """Every changed file: how, how much, what kind, and a mark for the pull request's own lines."""
    names = git(folder, "diff", "-M", "--no-ext-diff", "--name-status", "-z", start, head).split("\0")
    sizes = git(folder, "diff", "-M", "--numstat", "-z", start, head).split("\0")
    counts = {}
    index = 0
    while index < len(sizes) - 1:
        added, removed, path = sizes[index].split("\t", 2)
        if not path:  # Moved: the old and the new name follow.
            path, index = sizes[index + 2], index + 2
        counts[path] = (added, removed)
        index += 1
    machine = made_by_machine(folder, head)
    states = {"A": "added", "D": "deleted", "M": "changed", "R": "moved", "T": "changed", "C": "added"}

    def entry_of(state: str, was: str, path: str) -> dict:
        added, removed = counts.get(path, ("0", "0"))
        text, no_text = "", False
        try:
            text = git(folder, "cat-file", "blob", f"{start}:{was or path}" if state == "D" else f"{head}:{path}")
            no_text = "\0" in text[:8000]
        except NoCode:
            no_text = True
        if no_text:
            text = ""
        hidden = added == "-" and not no_text  # The repository can call a text file binary, and so hide its changes.
        if hidden:
            signs = [row.sign for row in rows_of(folder, start, head, path, was)]
            added, removed = str(signs.count("+")), str(signs.count("-"))
        if state == "D":
            text = ""
        entry = {
            "path": clean(path),
            "state": states.get(state, "changed"),
            "added": int(added) if added.isdigit() else 0,
            "removed": int(removed) if removed.isdigit() else 0,
            "kind": "generated" if any(fits(path, one) for one in machine) else kind_of(path, text),
            "own": own_mark(folder, start, head, path, was if state == "R" else "", hidden),
        }
        if hidden:
            entry["hidden"] = True
        if was and state == "R":
            entry["was"] = clean(was)
        if no_text or path != clean(path):  # A picture, a submodule, or a name that no link can hold.
            entry["binary"] = True
        return entry

    found = []
    index = 0
    while index < len(names) - 1:
        state = names[index][:1]
        moved = state in "RC"
        found.append((state, names[index + 1] if moved else "", names[index + 2 if moved else index + 1]))
        index += 3 if moved else 2
    with ThreadPoolExecutor(8) as pool:  # Each waits for git.
        entries = list(pool.map(lambda one: entry_of(*one), found))
    for entry, lines in zip(entries, shown_lines(folder, start, head, len(found))):
        entry["shown"] = lines
    return entries


def own_mark(folder: str, start: str, head: str, path: str, was: str = "", hidden: bool = False) -> str:
    """The same text for the same own change, wherever in the history it stands."""
    lines = changes.own_lines(folder, start, head, path, was, hidden)
    lines = [line for line in lines if not re.match(r"index [0-9a-f]+\.\.", line)] if lines[:1] else lines
    return hashlib.sha256("\n".join(lines).encode("utf-8", "surrogateescape")).hexdigest()[:16]


def size_of(files: list[dict]) -> dict:
    """Files and lines by kind."""
    total = {}
    for kind in ("source", "tests", "other", "generated"):
        rows = [file for file in files if file["kind"] == kind]
        total[kind] = [len(rows), sum(f["added"] for f in rows), sum(f["removed"] for f in rows)]
    return total


ORDINARY = (
    "UTF SHA ISO RFC CVE HTTP ES MD GPT H TLS RELEASE VERSION FIX FIXES FEAT FEATURE BUG HOTFIX CHORE SPRINT PR WEEK DAY "
    "PART PHASE STEP TEST NODE PYTHON JAVA"
).split()


def ticket_words(branch: str) -> str:
    """The name of a branch, so that a ticket in it stands alone."""
    return re.sub(r"[/_]", " ", branch).upper()


def tickets_in(repo: str, *texts: str) -> list[str]:
    """Ticket names, such as DEV-42, links to trackers, and the issues that the pull request closes."""
    text = "\n".join(filter(None, texts))
    closes = re.findall(r"\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?):? #(\d+)\b", text, re.I)
    links = re.findall(r"https?://[^\s)>\]\"']*(?:linear\.app|atlassian\.net|/issues/|notion\.)[^\s)>\]\"']*", text)
    names = re.findall(r"(?<![\w/-])[A-Z][A-Z0-9]{1,9}-\d{1,6}\b", text)
    ordinary = tuple(f"{one}-" for one in ORDINARY)
    links += [f"https://github.com/{repo}/issues/{number}" for number in closes]
    return list(dict.fromkeys([*links, *(name for name in names if not name.startswith(ordinary))]))


def said_by(items: list[dict], kind: str) -> list[dict]:
    """Comments in one form."""
    found = []
    for item in items:
        body = (item.get("body") or "").strip()
        user = item.get("user") or {}
        if not body:
            continue
        found.append(
            {
                "id": f"{kind}-{item['id']}",
                "who": user.get("login", "ghost"),
                "bot": user.get("type") == "Bot",
                "when": item.get("updated_at") or item.get("submitted_at") or "",
                "url": item.get("html_url", ""),
                "path": item.get("path", ""),
                "line": item.get("line") or item.get("original_line") or 0,
                "outdated": bool(item.get("path")) and not item.get("line"),
                "answers": f"{kind}-{item['in_reply_to_id']}" if item.get("in_reply_to_id") else "",
                "state": item.get("state", ""),
                "body": body,
            }
        )
    return found


def of_pull(repo: str, number: int, copy: str = "") -> dict:
    """Everything a guide needs to know about a pull request."""
    pull = github(f"repos/{repo}/pulls/{number}")
    if not isinstance(pull, dict):
        raise NoFacts("GitHub gave no pull request")
    repo = pull["base"]["repo"]["full_name"]  # A renamed repository answers with its new name.
    folder = copy or local_copy(repo) or own_copy(repo)
    head, target = pull["head"]["sha"], pull["base"]["ref"]
    fetch(folder, repo, f"pull/{number}/head", f"refs/heads/{target}")
    if not has(folder, head):
        fetch(folder, repo, head)
    if not has(folder, head):
        raise NoFacts(f"the code at {head[:12]} could not be fetched into {folder}")
    if is_own_copy(folder):
        get_files(folder, head)
    state = "merged" if pull.get("merged") else "draft" if pull.get("draft") else pull["state"]
    # After a merge, the target branch holds the pull request. Compare with the branch from before.
    merge = pull.get("merge_commit_sha") if pull.get("merged") else ""
    start = ""
    # When the target branch simply moved to the head, the commit before it is the pull request's own.
    for base in [f"{merge}^1", pull["base"]["sha"]] if merge and merge != head else [pull["base"]["sha"]]:
        if not has(folder, base):
            fetch(folder, repo, base.replace("^1", ""))
        try:
            start = changes.own_start(folder, base, head)
            break
        except changes.CannotTell:
            continue
    if not start:
        raise NoFacts("git cannot tell which commits belong to this pull request")
    own = pull["head"].get("repo") or {}
    author = pull.get("user") or {}
    return {
        **code_facts(folder, repo, start, head, base),
        "on_github": True,
        "number": number,
        "title": pull["title"],
        "state": state,
        "author": author.get("login", "ghost"),
        "url": pull["html_url"],
        "private": bool(pull["base"]["repo"].get("private")),
        "fork": "" if own.get("full_name") == repo else own.get("full_name") or "a deleted fork",
        "target": target,
        "branch": pull["head"]["ref"],
        "description": (pull.get("body") or "").strip(),
        "tickets": tickets_in(repo, pull["title"], pull.get("body") or "", ticket_words(pull["head"]["ref"])),
        "comments": sorted(
            said_by(github_all(f"repos/{repo}/issues/{number}/comments"), "comment")
            + said_by(github_all(f"repos/{repo}/pulls/{number}/comments"), "line")
            + said_by(github_all(f"repos/{repo}/pulls/{number}/reviews"), "review"),
            key=lambda one: one["when"],
        ),
    }


def of_range(folder: str, base: str, head: str, branch: str) -> dict:
    """A branch without a pull request."""
    try:
        base, head = changes.commit(folder, base, "target"), changes.commit(folder, head, "commit")
        start = changes.own_start(folder, base, head)
    except changes.CannotTell as err:
        raise NoFacts(str(err)) from None
    repo = repo_of(folder)
    dirty = git(folder, "status", "--porcelain").splitlines() if head == changes.commit(folder, "HEAD", "commit") else []
    commits = code_facts(folder, repo, start, head, base)
    first = commits["commits"][0]["title"] if commits["commits"] else branch
    return {
        **commits,
        "not_committed": len(dirty),
        "number": 0,
        "title": first if len(commits["commits"]) == 1 else branch.replace("-", " ").replace("/", ": "),
        "state": "no pull request",
        "author": "",
        "url": "",
        "private": True,
        "fork": "",
        "target": "",
        "branch": branch,
        "description": "",
        "tickets": tickets_in(repo, ticket_words(branch), *(f"{one['title']}\n{one['body']}" for one in commits["commits"])),
        "comments": [],
    }


def code_facts(folder: str, repo: str, start: str, head: str, base: str) -> dict:
    log = git(folder, "log", "--reverse", "--no-merges", "--format=%H%x00%an%x00%aI%x00%s%x00%b%x00", f"{start}..{head}")
    # Commits that came in from the target branch are not the pull request's own.
    others = set(git(folder, "rev-list", head, f"^{start}", "--no-merges").split())
    words = [clean(one) for one in log.split("\0")[:-1]]  # Git allows every other sign in a message.
    rows = [[one.strip("\n") for one in words[at : at + 5]] for at in range(0, len(words), 5)]
    files = files_of(folder, start, head)
    return {
        "format": FORMAT,
        "repo": repo,
        "name": repo or f"local/{re.sub(r'[^A-Za-z0-9._-]+', '-', Path(folder).name)}",
        "folder": folder,
        "head": head,
        "base": changes.commit(folder, base, "target"),
        "start": start,
        "commits": [
            {"id": r[0], "author": r[1], "when": r[2], "title": r[3], "body": r[4].strip()} for r in rows if r[0] in others
        ],
        "not_committed": 0,
        "on_github": bool(repo) and bool(git(folder, "branch", "-r", "--contains", head).strip()),
        "files": files,
        "size": size_of(files),
        "read": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
    }


def gather(ref: str, copy: str = "") -> dict:
    """Facts for a number, an address, a range such as main...HEAD, or a branch. Empty: this branch."""
    ref = ref.strip()
    if copy:
        copy = top_of(copy)
        if not copy:
            raise NoFacts("the folder of --repo is not a copy of a repository")
    folder = copy or "."
    link = PULL_URL.search(ref)
    if link:
        return of_pull(link.group(1), int(link.group(2)), copy)
    if re.match(r"https?://", ref):
        raise NoFacts("this is not the address of a pull request on github.com. No other place works yet")
    repo = repo_of(folder)
    if re.fullmatch(r"#?\d+", ref):
        if not repo:
            raise NoFacts("run this in a copy of the repository, or give the address of the pull request")
        return of_pull(repo, int(ref.lstrip("#")), copy)
    try:
        folder = git(folder, "rev-parse", "--show-toplevel").strip()
    except NoCode:
        raise NoFacts("run this in a copy of the repository, or give the address of the pull request") from None
    if ".." in ref:
        base, _dots, head = ref.partition("..")
        return of_range(folder, base or "HEAD", head.lstrip(".") or "HEAD", branch_of(folder, head.lstrip(".") or "HEAD"))
    branch = ref or branch_of(folder, "HEAD")
    if repo:
        owner = repo.split("/")[0]
        try:
            pulls = github(f"repos/{repo}/pulls?state=all&head={owner}:{quote(branch, safe='')}&per_page=1")
        except NoFacts:
            pulls = []  # Without GitHub the branch still has code.
        if isinstance(pulls, list) and pulls and pulls[0]["head"]["ref"] == branch:
            return of_pull(repo, pulls[0]["number"], folder)
    return of_range(folder, default_branch(folder), ref or "HEAD", branch)


def top_of(folder: str) -> str:
    """The top folder of a copy, whatever folder in it was named. Empty when it is not one."""
    for question in ("--show-toplevel", "--absolute-git-dir"):  # A bare copy has no top folder.
        try:
            top = git(str(Path(folder).expanduser()), "rev-parse", question).strip("\n")
        except NoCode:
            continue
        if top:
            return top
    return ""


def branch_of(folder: str, name: str) -> str:
    try:
        return git(folder, "rev-parse", "--abbrev-ref", name).strip().removeprefix("origin/")
    except NoCode:
        return name


def default_branch(folder: str) -> str:
    for name in ("refs/remotes/origin/HEAD", "refs/remotes/origin/main", "refs/remotes/origin/master", "main", "master"):
        try:
            git(folder, "rev-parse", "--verify", "-q", name)
            return name
        except NoCode:
            continue
    raise NoFacts("this copy has no main branch to compare with. Give a range, such as main...HEAD")
