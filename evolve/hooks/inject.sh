#!/usr/bin/env bash
# Injects the evolved instructions for the skill being invoked, plus the write-back protocol.
#
# Fires on two paths: the Skill tool (PreToolUse) and a user-typed `/skill` (UserPromptSubmit).
# The evolution file is `<dir>/<skill>.md` for each dir in EVOLVE_DIR (a colon-separated list,
# default ~/.evolutions; generic first, personal last), plugin prefix stripped, so
# `caveman:caveman` and `/caveman` both resolve to `caveman.md`. A single dir behaves as before.
# Overlays may carry `base: <hash>` front matter; a mismatch with the installed SKILL.md is flagged
# as drift. Point a dir at a folder inside an Obsidian vault to browse and edit the files there.
#
# Fail-open: any parse problem exits 0 with no output.

input=$(cat)
command -v jq >/dev/null || exit 0

event=$(jq -r '.hook_event_name // empty' <<<"$input" 2>/dev/null)
case "$event" in
  PreToolUse)       skill=$(jq -r '.tool_input.skill // empty' <<<"$input") ;;
  UserPromptSubmit) skill=$(jq -r '.prompt // empty' <<<"$input" | sed -nE 's#^/([A-Za-z0-9:_-]+).*#\1#p') ;;
  *) exit 0 ;;
esac

skill=${skill##*:}
[ -n "$skill" ] || exit 0
case "$skill" in evolve|help|clear|compact|config|plugin|model|init) exit 0 ;; esac

# EVOLVE_DIR is one directory or a colon-separated list, generic first, personal last.
# Later layers override earlier ones; every layer overrides the skill's own SKILL.md.
# New lessons are written to EVOLVE_WRITE_DIR if set, otherwise to the last directory.
roots=${EVOLVE_DIR:-$HOME/.evolutions}
write_root=${EVOLVE_WRITE_DIR:-${roots##*:}}
here=$(dirname "$0")
cwd=$(jq -r '.cwd // empty' <<<"$input" 2>/dev/null)

base_info=$(bash "$here/base-hash.sh" "$skill" "${cwd:-$PWD}" 2>/dev/null)
base_hash=${base_info%% *}

layers=""
found=0
old_ifs=$IFS
IFS=':'
for root in $roots; do
  [ -n "$root" ] || continue
  file="$root/$skill.md"
  [ -f "$file" ] || continue
  found=$((found + 1))
  name=$(basename "$root")
  # An optional front-matter block (--- ... ---) holds `base: <hash>`; it is metadata, not instructions.
  stored=$(awk 'NR==1 && /^---$/ {fm=1; next} fm && /^---$/ {exit} fm && /^base:/ {sub(/^base:[ \t]*/, ""); print; exit}' "$file")
  content=$(awk 'NR==1 && /^---$/ {fm=1; next} fm && /^---$/ {fm=0; next} !fm {print}' "$file")
  drift=""
  if [ -n "$stored" ] && [ -n "$base_hash" ] && [ "$stored" != "$base_hash" ]; then
    drift="
> DRIFT: this layer was written against SKILL.md $stored, but the installed one is $base_hash. Before relying on rules here, check that they still fit the current SKILL.md. Tell the user which rules look stale; once they confirm the layer is current, set \`base: $base_hash\` in its front matter."
  fi
  layers="$layers
### Layer \`$name\` ($file)$drift

$content
"
done
IFS=$old_ifs

if [ "$found" -gt 0 ]; then
  body="## Evolved instructions for \`$skill\`
Layers are listed generic to personal. Where they conflict with each other, the later layer wins; where they conflict with the skill's own SKILL.md, they all win — they are the user's and your accumulated corrections.
$layers"
else
  body="No evolution file yet for \`$skill\` (searched: $roots)."
fi

file="$write_root/$skill.md"
ctx="$body

## Evolve protocol
When this task ends, if the user corrected how the skill behaved, a step in the skill was wrong or outdated, or you found a clearly better approach that applies to every future use of this skill: append one bullet under \`## Instructions\` and one dated line under \`## Log\` in $file (create it with those two headings if missing${base_hash:+, and \`base: $base_hash\` in its front matter}), then tell the user in one line what you recorded. Record durable rules only — never task state, project facts, or things the user said apply just this once. Never rewrite or delete existing bullets or sections unless the user asks; they may have written them. Only $file is written back; other layers are read-only unless the user asks."

jq -n --arg e "$event" --arg c "$ctx" \
  '{hookSpecificOutput:{hookEventName:$e,additionalContext:$c}}'
