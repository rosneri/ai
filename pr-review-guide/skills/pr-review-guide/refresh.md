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
- Adds `class="sec"` on known sections, the Not affected group, and an empty
  Suggestions slot when those are missing.
- Adds the Human / Detailed shell. If the guide has no Lesson or Story steps,
  the page stays in Detailed until the guide is regenerated.
- Adds an empty Technical path when that walk is missing. The Technical button
  stays hidden until the guide has Technical steps.
- Removes diffs and snippets from the impact table **Go to** cells. Open file and
  Review stay.
- Writes `file.html.bak` unless `--no-backup`. `--dry-run` lists files only.

Skip a file that is not a filled guide (`<main>` with `<details>`).
