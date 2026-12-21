# evolve

Self-evolving, adaptable skills. Every skill gets an overlay file that a hook injects on top of its
SKILL.md on each invocation. The skill itself is never modified, so you can adapt skills you don't
own (plugins, team skills) and keep the adaptations in your own repo.

## Layers

`EVOLVE_DIR` is a directory or a colon-separated list of directories, generic first, personal last
(default `~/.evolutions`):

```json
{ "env": { "EVOLVE_DIR": "/Users/me/work/company-skills/evolutions:/Users/me/.evolutions" } }
```

For each skill, every layer's `<skill>.md` is injected in order. Later layers win over earlier ones;
all win over the skill's SKILL.md. Lessons Claude learns are appended to `EVOLVE_WRITE_DIR`
(default: the last directory). A single directory behaves exactly as in 0.1.

A typical setup: a private company repo holds `evolutions/` with company conventions layered on public
skills, and `~/.evolutions` holds personal lessons on top.

## Adapt a skill

`/evolve adapt <skill> [--layer <name>]` reads the base skill, asks what should differ, and writes the
overlay to the chosen layer (named by its directory's basename) after you approve the diff.

## Overlay format

Plain markdown. `## Instructions` (one-line rules) and `## Log` are appended to by Claude; add any other
`##` sections for longer adaptations. Optional front matter `base: <hash>` records the first 12 hex
chars of the SHA-256 of the base SKILL.md. When the installed SKILL.md changes, the hook flags the layer
as drifted so stale rules get reviewed. `hooks/base-hash.sh <skill>` prints the current hash and path.

## Other commands

`/evolve` lists overlays, `/evolve <skill>` reviews the session for lessons, `show <skill>` and
`reset <skill>` inspect or clear one. See `skills/evolve/SKILL.md` for the full protocol, including how
to wire always-on plugins that never pass through the Skill tool.

## Requirements

`bash`, `jq`, and `sha256sum` or `shasum` (drift checks are skipped without one). The hook fails open.
