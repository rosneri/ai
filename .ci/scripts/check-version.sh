#!/usr/bin/env bash
set -euo pipefail

# Installed plugins update only when the version in plugin.json changes. Fail when a
# plugin's skills changed and its version did not go up.
# Usage: check-version.sh <plugin> <base-ref>

PLUGIN="${1:?plugin folder}"
BASE="${2:?base ref}"
MANIFEST="$PLUGIN/.claude-plugin/plugin.json"

if git diff --quiet "$BASE...HEAD" -- "$PLUGIN/skills" "$PLUGIN/.claude-plugin"; then
  echo "$PLUGIN: nothing that people install has changed."
  exit 0
fi

BEFORE=$(git show "$(git merge-base "$BASE" HEAD):$MANIFEST" | jq -r .version)
AFTER=$(jq -r .version "$MANIFEST")

if [ "$BEFORE" = "$AFTER" ] || [ "$(printf '%s\n%s\n' "$BEFORE" "$AFTER" | sort -V | tail -1)" != "$AFTER" ]; then
  echo "::error file=$MANIFEST::$PLUGIN changed, so raise its version above $BEFORE. It is $AFTER."
  exit 1
fi
if ! grep -q "^## $AFTER$" "$PLUGIN/CHANGELOG.md"; then
  echo "::error file=$PLUGIN/CHANGELOG.md::Say what changed under a \"## $AFTER\" heading."
  exit 1
fi
echo "$PLUGIN: $BEFORE to $AFTER."
