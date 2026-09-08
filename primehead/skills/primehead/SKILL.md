---
name: primehead
description: >
  Installs, explains, or diagnoses primehead: a launcher that runs Prime Agent through the Headroom
  compression proxy only when that proxy passes a real health check, and through plain prime-agent
  when it does not. Use when the user says "install primehead", "run prime-agent through headroom",
  "why is my prime session not compressed", or asks about headroom routing for Prime Agent, the
  /readyz gate, provider base URLs, or primehead's flags and environment variables.
user_invocable: true
---

# primehead

`scripts/primehead` launches Prime Agent through a local [Headroom](https://github.com/headroomlabs-ai/headroom)
proxy when the proxy is **provably healthy**, and through plain `prime-agent` when it is not. Same
health gate as the `claudehead` plugin, different plumbing — Prime Agent forces two changes.

## Why this is not `headroom wrap`

1. **`headroom wrap` has no prime-agent target.** Its subcommands are one hardcoded command per tool
   (aider, claude, cline, codex … zcode) with no generic mode. Headroom's own help says to use
   `headroom proxy` plus your own env for anything else, so primehead drives the proxy directly.
2. **Prime Agent ignores `ANTHROPIC_BASE_URL`.** Every provider passes the model catalog's `baseUrl`
   to the SDK, so the env var the vendored Anthropic SDK would read is dead code. There are exactly
   two supported hooks: `~/.prime/agent/models.json` → `providers.<name>.baseUrl` (durable, global),
   or `pi.registerProvider(name, { baseUrl })` from an extension (per run).

primehead uses the **extension** hook (`extensions/headroom-provider.ts`, loaded with
`prime-agent -e`). Routing then lives in one process for one run: a dead proxy can never leak into a
plain session, and a killed wrapper leaves nothing to clean up. The `models.json` route would mean
rewriting global config on every launch and restoring it on exit — one crash and every future
session points at a dead port.

Keep the extension where it is. Anything in `~/.prime/agent/extensions/` auto-loads in **every**
session, which is exactly what this design avoids.

## Install

```bash
bash "${CLAUDE_PLUGIN_ROOT}/skills/primehead/scripts/install.sh"
```

Outside Claude Code, run `scripts/install.sh` from this skill's directory. It installs
`headroom-ai[all]` if missing and links `primehead` into `~/.local/bin`. Then use `primehead`
anywhere you would use `prime-agent`.

## The gate

Healthy means HTTP 200 on `/readyz` (or `/health`) **and** a body reporting
`"service": "headroom-proxy"` **and** `"ready": true`. `/readyz` 503s until every subsystem is up;
`/health` always returns 200, so there the body is the only signal.

| State      | Meaning                          | Action                                       |
| ---------- | -------------------------------- | -------------------------------------------- |
| `healthy`  | Ready proxy answering            | `prime-agent -e headroom-provider.ts`        |
| `starting` | Answering but `ready: false`     | Wait `PRIMEHEAD_READY_TIMEOUT`, re-probe     |
| `foreign`  | Port answers but is not headroom | **Never bind over it** — plain `prime-agent` |
| `closed`   | Nothing listening                | Start a detached proxy, wait, re-probe       |

Port `8787` is also `claudehead`'s default, so a healthy proxy started by either wrapper is reused
by the other.

## Commands

```bash
primehead --primehead-status        # install + proxy health + the routing decision
primehead --primehead-stop          # stop the proxy primehead started
primehead --primehead-logs          # tail -f the proxy log
primehead --primehead-plain [args]  # force plain prime-agent, skip the probe
primehead --primehead-headroom [..] # require headroom: fail instead of falling back
primehead --primehead-port N [args] # use a different proxy port for this run
```

Everything else passes through to Prime Agent untouched. Management subcommands (`model`, `session`,
`mcp`, `package`, `status`, `doctor`, `agents`, …) always run plain: no model traffic, nothing to
compress.

## Diagnosing

`primehead --primehead-status` prints the probe URL, the extension path, the resolved binaries, the
proxy state, and the decision.

- **"port N answers … but is not a headroom proxy"** — something else owns the port. Find it with
  `lsof -nP -iTCP:8787 -sTCP:LISTEN`, or set `PRIMEHEAD_PORT`.
- **"proxy never became ready"** — read the log with `primehead --primehead-logs`.
- **Routing silently not applied** — confirm requests reach the proxy:
  `curl -s 127.0.0.1:8787/stats | jq .summary.api_requests` before and after a prompt.

## Configuration

| Variable                  | Default     | Purpose                                |
| ------------------------- | ----------- | -------------------------------------- |
| `PRIMEHEAD_PORT`          | `8787`      | Proxy port (shared with claudehead)    |
| `PRIMEHEAD_HOST`          | `127.0.0.1` | Proxy host                             |
| `PRIMEHEAD_MODE`          | `auto`      | `auto` \| `headroom` \| `plain`        |
| `PRIMEHEAD_PROVIDERS`     | `anthropic` | Providers to re-point, comma-separated |
| `PRIMEHEAD_READY_TIMEOUT` | `45`        | Seconds to wait for a cold proxy       |
| `PRIMEHEAD_PROBE_TIMEOUT` | `2`         | Seconds per health request             |
| `PRIMEHEAD_NO_START`      | `0`         | `1` only reuses a running proxy        |
| `PRIMEHEAD_QUIET`         | `0`         | `1` suppresses the routing line        |
| `PRIMEHEAD_EXTENSION`     | —           | Override the provider extension path   |

`baseUrl` shape differs per provider: the Anthropic SDK appends `/v1/messages` to a bare origin,
OpenAI-compatible SDKs append `/chat/completions` to a `/v1` base. The extension handles both
(`anthropic` → origin, everything else → origin + `/v1`). Gemini and Vertex shapes are not wired up.

## Worth knowing

- **OAuth works.** Prime Agent's Anthropic OAuth path also honours the overridden `baseUrl` and sends
  `Authorization: Bearer`; Headroom forwards the client's own credentials upstream.
- **Headroom labels the traffic `claude-code`**, because Prime Agent sends the `claude-cli`
  user-agent and `claude-code-*` beta headers on the OAuth path. Cosmetic, and it means the requests
  get Headroom's tuned coding profile instead of an unknown-agent default.
- **Nothing durable is written**: no `models.json`, no global extension, no MCP registration.

## Memory and learn

A proxy started by these wrappers runs `--memory --learn --no-memory-tools --no-memory-context`.
Both features are proxy-side, so they apply only to a proxy the wrapper started: `--primehead-status`
prints `start args` (what we would pass) beside `live feats` (what the running proxy has). A mismatch
means the proxy predates the flags — restart it with `--primehead-stop`.

What that combination actually does in `--mode cache`, which is the default:

| Piece                     | State  | Why                                                            |
| ------------------------- | ------ | -------------------------------------------------------------- |
| Traffic learning          | active | Not gated by cache mode or by the tool flags                   |
| Pattern storage (SQLite)  | active | `~/.headroom/memory.db`, one DB per resolved project           |
| `memory_save` / `_search` | off    | Rejected on subscription auth; unanswerable on streaming turns |
| Retrieved-context inject  | off    | Hard-skipped in cache mode anyway (`anthropic.py:2586`)        |

Set `PRIMEHEAD_MEMORY_TOOLS=1` to opt into the tools on an API key, `PRIMEHEAD_MEMORY_CONTEXT=1` only together
with `--mode token`, `PRIMEHEAD_MEMORY=0` / `PRIMEHEAD_LEARN=0` to turn either off, `PRIMEHEAD_MIN_EVIDENCE` to change
how many sightings persist a pattern (default 5), and `PRIMEHEAD_PROXY_ARGS` for any other proxy flag.

Learn writes `<repo>/CLAUDE.local.md` in every project Claude Code has opened, and strips an older
Headroom block from a team-shared `CLAUDE.md` if it finds one. Check `git status` after the first
flush. The first memory operation downloads an ~86 MB ONNX embedder into `~/.cache/huggingface/hub`.

### Compression posture

`PRIMEHEAD_DEDUPE`, `PRIMEHEAD_LOSSLESS_THEN_LOSSY`, and `PRIMEHEAD_PROTECT_READS` default to `1` and are **pinned, not
enabled**: the `coding` profile already seeds all three at proxy startup
(`seed_proxy_env_defaults()`, `server.py:5501`). Pinning matters only because seeding uses
`setdefault`, so a stale export in `~/.zshrc` would otherwise win — `server.py:1841` documents that
failure. To check the resolved posture, read the `Savings profile:` banner in
`~/.headroom/logs/proxy.log`; `ps eww` shows only the launch env and will not show seeded values.

Do **not** switch to `HEADROOM_MODE=token`. The `/stats` tip that suggests it fires on a bare
"more than 10 prefix-frozen requests" threshold. Compression must save >90% of the frozen prefix to
beat Anthropic's 90% cache read discount, and the measured average here is ~3%.

`PRIMEHEAD_COLD_RECOMPACT=1` (default) sets `HEADROOM_COLD_RECOMPACT`, which no profile sets. It fires only
when the prompt cache has provably lapsed (idle past the request's real TTL plus a 60s margin), where
the byte-identical splice would be preserving a dead cache; the recompaction is lossless in cache mode
and re-caches byte-stable. `headroom audit-reads` here shows 26 such gaps across 11 of 28 sessions.

`HEADROOM_TARGET_RATIO` is deliberately left unset. It does not recover the router's `ratio_too_high`
rejections — `min_ratio` is `1.0` at every pressure ("accept ANY real shrink"), so those are attempts
that did not shrink at all, not threshold rejections. The flag only pins the Kompress keep-ratio,
making text compression more lossy, for a small share of total savings. Use `PRIMEHEAD_PROXY_ARGS` to
measure it rather than adopting it.
