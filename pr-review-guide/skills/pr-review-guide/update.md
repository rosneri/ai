# A second run

start.py printed `UPDATE`: the draft holds the guide as it is, and the output lists everything that
changed in this pull request since then. Work that came in from the target branch is not in it, after
a merge, a rebase or a force-push too. Do not compare the commits yourself.

The guide must be true for the new commit, and the reader must see what is new. The script marks new,
changed and settled items by comparing them, so change only what has to change: a reworded sentence
that says the same thing looks new for no reason.

1. Read each change with the command next to it, and the new and edited comments.
2. In the draft, go through every `data-lost`. The code there is not as it was. Find the place again,
   correct `data-at` and what is said about it, then remove `data-lost`.
3. Correct every statement that is not true any more, wherever it stands: Lesson, Story, Technical, first screen,
   diagrams, tables and What is missing too. The main risk can be another one now. New commits can also make an old "nothing checks this" false.
4. Add items for what is new. A new file needs its row, or its article when it must be read closely.
5. An item that was fixed or answered stays, with `data-settled="Fixed in a1b2c3d: the wait has a limit now."`
   Do not delete it. An item that was settled in an earlier version can go. This holds for What matters and Risks. Steps of the
   paths, impact rows, suggestions and the cases in Overcomplication and
   Overengineering can go when they are not true or not needed any more.
   When its code is gone too, make it a `guess` without `data-at` and `<pre>`, or name the old lines with `old:`.
6. Keep the `id` on each item, also when you change its title. Marks and questions hang on it.
7. Keep Suggestions, unless the user asked for a new code review. Settle the ones that were done. A comment that its author deleted
   goes with its item.

Then run finish.py (step 4 in [SKILL.md](SKILL.md)). It keeps the version before. Tell the user which commits
the guide now covers and what is new in it.

## Only a correction

With `--again` the PR can be as it was. Then only what the user or a reader found is to do. Look at each finding in the code
first: it can be wrong too. Correct the same thing everywhere it is told. Check your corrections yourself, and let a subagent do it when
they change what the guide says about a risk. In What is missing, under `unread`, say who checked what.

## The guide is from an earlier version, or the PR outgrew it

- The first screen of the draft holds `…`: the guide is from version 0.6.0, which told less. The new places are open: the main risk, where to
  start, `data-tests` on risky items, and What is missing. Fill them ([content.md](content.md)). Then look for what is told twice, and keep it once.
- `GROWN`: the PR was tiny and is not any more. The draft has the parts of a full guide, open. start.py printed the files, the description and the comments again. Read the whole PR and fill them. What
  stood in the short guide stays, with its ids.

## The guide is written again

A guide from before version 0.6.0 cannot be updated item by item, so its first run reads the whole PR.
start.py says `WRITE THE GUIDE AGAIN` and names the old file. Start from the new draft. You can read
the old guide for what it found, but check each claim against the code. The user's questions stay.
