# Additive updates

A second run on the same PR or branch keeps the existing guide. It does not
rebuild from scratch unless the user asks.

Scratch words: "from scratch", "redo", "regenerate", "rebuild the guide".

## Find the existing guide

Look for a filled HTML guide for this PR or branch:

- the path the user named
- ticket `reviews/guide-<repo>-<n>.html`, and `reviews/guide.html` when it is this PR
- `~/pr-review-guides/pr-review-<number-or-branch>.html`

A filled guide has `<main>` with `<details>` and a recorded SHA in
`reviewed at <sha>`. Prefer the full SHA when the page stores it.

If none exists, this is a first run. Guide the whole current diff.

## Compare SHAs

1. Record the current head SHA.
2. Read the SHA from the existing guide.
3. If the SHAs are equal, or `git diff <old-sha>...<new-sha>` is empty:
   this is **no PR diff**.
4. If the SHAs differ and that diff is not empty: this is an **incremental diff**.

Uncommitted working-tree changes count as a new diff when the user asked to
guide the local branch, not only the pushed PR head. Say so in the header.

## No PR diff

Do not reread the PR. Do not rewrite Lesson, Story, Technical, or Detailed content.

If the template chrome changed (`data-prg-chrome` on `<html>` differs from
`refresh.py`, or chrome is missing): run [refresh.md](refresh.md) on that file.

If the template is already current: leave the file. Reply with the path and
that the guide is already at this SHA.

Refresh cannot invent Lesson, Story, or Technical steps. An old guide with no
steps stays Detailed until a scratch run. A guide with Lesson and Story keeps
those paths. Add Technical steps only when the user asks.

## Incremental diff

Read only `git diff <old-sha>...<new-sha>` (and the files that diff touches).
Do not reread the whole PR.

Update only what that diff changes:

- header SHA, size block, file lists
- What matters, impact, risks, diagrams, and Human steps whose facts moved
- new files, new rules, new risks from the new commits
- items whose code, line numbers, or claims the new commits invalidate

Keep every section, item, step, and question the new diff does not touch.
Keep Suggestions unless the user asked to refresh that code review.

Then restamp chrome with [refresh.md](refresh.md) if the template changed.
Write the new SHA. Say which commits the additive pass covered.

If the old SHA is missing from git (force-push, rebase), stop and say so.
Do not silently rebuild. Rebuild only if the user asks from scratch.

## Scratch

A scratch run ignores the existing content and writes a new guide from the
full current diff, including Lesson, Story, and Technical.
