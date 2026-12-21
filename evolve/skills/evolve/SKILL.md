---
name: evolve
description: >
  Inspect, edit, or curate the evolved instructions of a skill — the per-skill markdown file the
  evolve plugin injects on top of every invocation. With a skill name, reviews the current session
  for lessons about that skill and proposes edits to its file. Without one, lists every evolution
  file and when it last changed. "adapt <skill>" extends a skill with user- or company-specific
  changes in a named layer, without modifying the skill. Use when the user says "evolve <skill>",
  "adapt <skill>", "what has <skill> learned", "edit <skill> instructions", "reset <skill>
  evolution", or "/evolve".
user_invocable: true
arguments:
  - name: skill
    description: "Skill name to evolve (e.g. 'tdd'), or 'adapt <skill> [--layer <name>]'. Omit to list all evolution files."
    required: false
---

# evolve

The evolve plugin makes skills self-improving and adaptable. Each skill gets an overlay: one markdown
file per layer, `<layer dir>/<skill>.md`. The skill itself is never modified.

`EVOLVE_DIR` is one directory (default `~/.evolutions`) or a colon-separated list, **generic first,
personal last**:

```
EVOLVE_DIR=~/work/company-skills/evolutions:~/.evolutions
```

A hook injects every layer's file before each invocation of the skill (both `Skill` tool calls and a
user-typed `/skill`), followed by a short protocol telling Claude to append durable lessons at the
end of the task. Later layers override earlier ones, and all of them override the skill's SKILL.md.
Plugin prefixes are stripped: `caveman:caveman` and `/caveman` both read `caveman.md`. A layer is
named after its directory's basename. New lessons go to `EVOLVE_WRITE_DIR` if set, otherwise to the
last directory in the list; other layers are only written when the user asks (for example via
`adapt`). With a single directory everything works as it always did.

## File format

```markdown
---
base: 3f9a1c2b7d10
---

# <skill>

## Instructions

- Rules that amend or override SKILL.md. One line each. Newest last.

## <Any other heading>

Longer adaptations: paths, conventions, checklists, extra steps, examples.

## Log

- YYYY-MM-DD — what changed and why (one line)
```

- `## Instructions` and `## Log` are the sections Claude appends to. Add any other `##` sections for
  adaptations that don't fit in a bullet; the whole file is injected and Claude never rewrites sections
  it didn't write.
- The front matter is optional. `base` is the first 12 hex chars of the SHA-256 of the base skill's
  SKILL.md when the layer was written. If the installed SKILL.md hashes differently, the hook adds a
  drift warning to that layer so you can check which rules went stale. Get the current value with
  `bash ${CLAUDE_PLUGIN_ROOT}/hooks/base-hash.sh <skill>` (prints `<hash>  <path>`; it looks in
  `.claude/skills`, `~/.claude/skills`, then installed plugins).
- Both sections are hand-editable. The user owns the files; Claude appends to them.

## `/evolve` with no argument

List `*.md` in every directory of `${EVOLVE_DIR:-~/.evolutions}` with layer, last-modified date and
instruction count:

```bash
IFS=: read -ra dirs <<<"${EVOLVE_DIR:-$HOME/.evolutions}"
for d in "${dirs[@]}"; do
  for f in "$d"/*.md; do
    [ -f "$f" ] && printf '%s  %s/%s  %s rules\n' "$(date -r "$f" +%F)" "$(basename "$d")" "$(basename "$f" .md)" "$(grep -c '^- ' "$f")"
  done
done
```

Report the list, and mark any layer whose `base` no longer matches. Nothing else.

## `/evolve <skill>`

1. Read the skill's file in every layer if it exists; otherwise start from the format above in the
   write layer.
2. Review this session for evidence about how the skill should behave differently: user corrections,
   steps that failed or were skipped, better approaches found. Skip anything task-specific.
3. Propose the edits as a diff (added, changed, removed bullets) and wait for the user to approve,
   edit, or reject each one. Do not write before approval.
4. Write the file, add one dated `## Log` line summarizing the change, refresh `base` if the user
   confirms the layer is current, and print the final `## Instructions` section.

Sub-requests handled the same way: "reset <skill>" empties `## Instructions` (keep the Log, add a
line), "show <skill>" prints every layer's file with no changes.

## `/evolve adapt <skill> [--layer <name>]`

Extend a skill with changes specific to the user, their team or their company, without touching the
skill. Use it for deliberate adaptation, not session lessons.

1. Pick the layer: `--layer <name>` matches a directory basename in `EVOLVE_DIR`. Without it, use the
   write layer. If the name matches nothing, list the layers and ask. Never create a directory the
   user didn't name.
2. Read the base skill (`hooks/base-hash.sh <skill>` gives its path and hash) and the layer's existing
   file. If the skill can't be found, say so and ask for its location.
3. Ask what to change, in one batch of questions at most: what should differ (conventions, paths,
   tools, extra or skipped steps, tone), and whether it applies to everyone on that layer or only the
   user. Propose, don't interview forever.
4. Draft the overlay as a diff. Use `## Instructions` bullets for short rules and a titled `##`
   section for longer material. Don't copy the base skill's text; say only what differs and which part
   of the skill it overrides.
5. After approval, write the file with `base: <hash>` in its front matter and one `## Log` line, then
   show the result. Tell the user where it lives and that it is injected from the next invocation on.
6. If the layer already has `base` set and it differs from the current hash, review the existing rules
   against the new SKILL.md first and propose removals or rewrites for stale ones.

## Composing into a plugin that is not invoked as a skill

Always-on plugins (hook-injected modes, agents) never pass through the Skill tool, so the hook can't
see them. Add one line to their instructions instead:

```
Read <dir>/<name>.md for each dir in ${EVOLVE_DIR:-~/.evolutions} (colon-separated, later dirs win)
and follow them; they override this file.
Append durable lessons to the last dir's file under `## Instructions` and a dated line under `## Log`.
```

That is the whole protocol. No dependency on this plugin is required.

## Obsidian

Set `EVOLVE_DIR` to a folder inside the vault, e.g. in `~/.claude/settings.json`:

```json
{ "env": { "EVOLVE_DIR": "/Users/me/vaults/notes/evolutions" } }
```

Files are plain markdown, so the vault indexes, links, and versions them like any other note.
