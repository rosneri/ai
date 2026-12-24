# Additive updates

A second run on the same PR or branch keeps the existing guide. It does not
rebuild from scratch unless the user asks.

Scratch words: "from scratch", "redo", "regenerate", "rebuild the guide".

## Find the existing guide

```
python3 find.py --repo <owner>/<name> --pr <n> --folder <where a new guide would go>
```

Use `--branch <name>` when there is no PR. Two repositories can have a PR with the
same number, so never pick a guide by its file name.

- `guide`: this is the guide to update. An `older` one stays as it is.
- `ask`: an old guide that does not say which PR it is about. Ask the user if it is
  this one. If not, or if they do not know, leave it and make a new guide.
- Only `write`: this is a first run. Guide the whole current diff and write it there.

When the user named a guide themselves, use that one. If its header names another
repository or PR than the one asked for, say so and stop.

The guide's commit is `data-head` on `<main>`. An older guide has it only in
`reviewed at <sha>` in the header. Prefer the full SHA.

## Find what changed

1. Record the current head SHA. Read the SHA from the existing guide. If the page
   holds a short SHA, resolve it with `git rev-parse`.
2. Fetch the target branch and the PR head: `git fetch origin <base> pull/<n>/head`.
3. Ask what changed in the PR itself:

```
python3 changes.py --repo <local copy> --base origin/<base> --old <guide SHA> --new <head SHA>
```

Run it from this skill's folder. Never use `git diff <old-sha>...<new-sha>` instead:
after a merge from the target branch, that diff holds other people's work.

- `same`: this is **no PR diff**. The head can differ, for example after a merge or a rebase.
- `changed`: this is an **incremental diff**. Each file comes with a state and the
  command that shows its change.
- `cannot tell`: stop. See "Cannot tell" below.

Uncommitted working-tree changes count as a new diff when the user asked to
guide the local branch, not only the pushed PR head. Say so in the header.

## Cannot tell

The old commit is gone, the PR is already merged, or git cannot compare. Do not
guess from another diff, and do not change the guide. Tell the user the reason
that `changes.py` printed, and offer a rebuild from scratch. Rebuild only after a yes.

## No PR diff

Do not reread the PR. Do not rewrite Lesson, Story, Technical, or Detailed content.
If the head SHA moved, write the new SHA, after `python3 versions.py keep <guide path>`.

If the template chrome changed (`data-prg-chrome` on `<html>` differs from
`refresh.py`, or chrome is missing): run [refresh.md](refresh.md) on that file.

If the template is already current: leave the file. Reply with the path and
that the guide is already at this SHA.

Refresh cannot invent Lesson, Story, or Technical steps. An old guide with no
steps stays Detailed until a scratch run. A guide with Lesson and Story keeps
those paths. Add Technical steps only when the user asks.

## Incremental diff

Save the version before the change, once per run:

```
python3 versions.py keep <guide path>
```

Read the changes with the commands that `changes.py` printed, and the files they
touch. Do not reread the whole PR. What each state means for the guide:

- `new` and `changed`: read the command's diff. For `changed`, it can show the PR's
  whole change to that file. Compare it with what the guide says.
- `gone`: the PR no longer touches this file. Remove what the guide says about it.
- `resolved`: only a conflict with the target branch was fixed. Check that the
  guide's line numbers and claims about this file still hold.

Update only what those changes touch:

- `data-head` and the other `data-` values on `<main>`, header SHA, size block, file lists.
  Add the values to an older guide that has none
- What matters, impact, risks, diagrams, and Human steps whose facts moved
- new files, new rules, new risks from the new commits
- items whose code, line numbers, or claims the new commits invalidate

Keep every section, item, step, and question the new diff does not touch.
Keep Suggestions unless the user asked to refresh that code review.

Then restamp chrome with [refresh.md](refresh.md) if the template changed.
Write the new SHA. Say which commits the additive pass covered.

## Scratch

A scratch run ignores the existing content and writes a new guide from the
full current diff, including Lesson, Story, and Technical. If the new guide goes
to the path of the old one, run `python3 versions.py keep <guide path>` first.

## Go back

`python3 versions.py list <guide path>` shows the saved versions.
`python3 versions.py restore <guide path> <number>` goes back to one. The guide
from before that is saved too.
