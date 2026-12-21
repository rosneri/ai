#!/usr/bin/env bash
# Prints "<hash>  <path>" for the base SKILL.md of a skill, or nothing if it can't be found.
# Usage: base-hash.sh <skill> [cwd]
#
# Search order: <cwd>/.claude/skills, ~/.claude/skills, then installed plugins under
# ~/.claude/plugins. The hash is the first 12 hex chars of the file's SHA-256. Evolve stores it
# as `base:` in an overlay's front matter and compares it later to flag drift.
#
# Fail-open: no match, no hash tool, or any error prints nothing and exits 0.

skill=${1:-}
cwd=${2:-$PWD}
[ -n "$skill" ] || exit 0
case "$skill" in */*|*..*) exit 0 ;; esac

path=
for cand in "$cwd/.claude/skills/$skill/SKILL.md" "$HOME/.claude/skills/$skill/SKILL.md"; do
  if [ -f "$cand" ]; then path=$cand; break; fi
done
if [ -z "$path" ] && [ -d "$HOME/.claude/plugins" ]; then
  path=$(find "$HOME/.claude/plugins" -maxdepth 8 -path "*/skills/$skill/SKILL.md" 2>/dev/null | head -n 1)
fi
[ -n "$path" ] || exit 0

if command -v sha256sum >/dev/null; then
  hash=$(sha256sum "$path" 2>/dev/null)
elif command -v shasum >/dev/null; then
  hash=$(shasum -a 256 "$path" 2>/dev/null)
else
  exit 0
fi
hash=${hash%% *}
[ -n "$hash" ] || exit 0
printf '%s  %s\n' "${hash:0:12}" "$path"
