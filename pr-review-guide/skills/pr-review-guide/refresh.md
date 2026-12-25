# Refresh existing guides

Each HTML guide holds the design it was made with (styles, sidebar, scripts). After the
design changed, refresh the guides. Do not rebuild the review content.

This never looks at the pull request. When the PR has changed, use start.py ([SKILL.md](SKILL.md)). finish.py
writes the current design, so a guide that it wrote needs no refresh.

```
python3 refresh.py PATH
```

`PATH` is a guide file or a `reviews/` folder. No PATH refreshes
the guides in the usual folders: `~/pr-review-guides/` and `~/Developer/tickets/*/reviews/`, or the user's own
([README](../../README.md)). A copy to send is not a guide, so it stays as it is.

- Keeps `<title>` and `<main>`.
- Replaces everything around the review with the current design, from [design/](design/).
- Shows page code that came in from the pull request as text, and hides likely passwords and keys.
  Prints what it found.
- Sends old links into the code to GitHub. From the list, a click still opens the editor when the
  code there is the same. Nothing else in the review changes.
- Puts the libraries for diagrams and diffs in `.prg-lib/` next to the guide.
- Adds `class="sec"` on known sections, and an empty Suggestions slot when it is missing.
- Adds no other content. The page says "Not in this older guide" where the guide lacks a path or
  a section.
- Removes diffs and snippets from the impact table **Go to** cells. Open file and
  Review stay.
- Keeps every code block exactly. A guide where that is not certain is left as it is
  and reported as `fail`. The other guides are still refreshed.
- Saves the version before the refresh next to the guide: `file.html.bak`, then
  `file.html.2.bak`, and so on. No saved version is ever replaced.
- Copies all guides once, before the first change, and prints where.
- `--dry-run` lists files only.

Skips a file in a folder that is not a filled guide (`<main>` with `<details>`). A named file that is none fails.
Exit code 1 means at least one guide failed, or there was none. Tell the user which and why.

A refresh keeps the guide's date, so it does not move up in the list.

## Guides that an old refresh damaged

Refreshing with version 0.1.0 could change backslashes in a guide's code. When the user asks
to check for damaged guides, or a guide shows broken code:

```
python3 damage.py [PATH ...]
```

It changes nothing and answers `fine`, `damaged`, `rebuild` or `cannot tell` for each guide, with
the reason. Show the user that list. Then:

- `damaged`: offer the repair. After a yes, run `python3 damage.py --repair PATH ...`. Only the
  damaged code changes, and the damaged version is kept.
- `rebuild`: the guide may describe someone else's work, from a rerun after a merge. Offer a
  rebuild: `start.py REF --scratch`.
- `cannot tell`: say why. Text and diagrams can be compared only when a saved version exists.
