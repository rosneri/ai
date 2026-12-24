# Refresh existing guides

Existing HTML guides bake in the template chrome (CSS, sidebar, scripts). After a
template change, restamp them. Do not rebuild the review content.

Use this when a rerun finds **no new PR diff** and the template changed
([update.md](update.md)). If the PR has new commits, patch the guide first, then
restamp chrome if needed.

```
python3 refresh.py PATH
```

`PATH` is a guide file or a `reviews/` folder. No PATH refreshes
`~/Developer/tickets/*/reviews/*.html` and `~/pr-review-guides/*.html`.

- Keeps `<title>` and `<main>`.
- Replaces head, sidebar, and scripts from [template.html](template.html).
- Shows page code that came in from the pull request as text, and hides likely passwords and keys.
  Prints what it found. This is the only change to the review itself.
- Puts the libraries for diagrams and diffs in `.prg-lib/` next to the guide.
- Adds `class="sec"` on known sections, the Not affected group, and an empty
  Suggestions slot when those are missing.
- Adds the Human / Detailed shell. If the guide has no Lesson or Story steps,
  the page stays in Detailed until the guide is regenerated.
- Adds an empty Technical path when that walk is missing. The Technical button
  stays hidden until the guide has Technical steps.
- Removes diffs and snippets from the impact table **Go to** cells. Open file and
  Review stay.
- Keeps every code block exactly. A guide where that is not certain is left as it is
  and reported as `fail`. The other guides are still refreshed.
- Saves the version before the refresh next to the guide: `file.html.bak`, then
  `file.html.2.bak`, and so on. No saved version is ever replaced.
- Copies all guides once, before the first change, and prints where.
- `--dry-run` lists files only.

Skips a file that is not a filled guide (`<main>` with `<details>`).
Exit code 1 means at least one guide failed. Tell the user which and why.

A refresh keeps the guide's date, so it does not move up in the list.

To go back: `python3 versions.py list PATH`, then `python3 versions.py restore PATH NUMBER`.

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
  scratch rebuild ([update.md](update.md)).
- `cannot tell`: say why. Text and diagrams can be compared only when a saved version exists.
