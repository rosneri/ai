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
3. Correct every statement that is not true any more, wherever it stands: Lesson, Story, Technical, TL;DR,
   diagrams and tables too. New commits can also make an old "nothing checks this" false.
4. Add items for what is new. New files need a row in the file tables.
5. An item that was fixed or answered stays, with `data-settled="Fixed in a1b2c3d: the wait has a limit now."`
   Do not delete it. An item that was settled in an earlier version can go.
6. Keep the `id` on each item, also when you change its title. Marks and questions hang on it.
7. Keep Suggestions, unless the user asked for a new code review. Settle the ones that were done.

Then run finish.py (step 4 in [SKILL.md](SKILL.md)). It keeps the version before. Tell the user which commits
the guide now covers and what is new in it.

## The guide is written again

A guide from before version 0.6.0 cannot be updated item by item, so its first run reads the whole PR.
start.py says `WRITE THE GUIDE AGAIN` and names the old file. Start from the new draft. You can read
the old guide for what it found, but check each claim against the code. The user's questions stay.
