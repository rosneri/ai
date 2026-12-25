# Changes

## 0.2.0

What changes for you:

- **A refresh never changes the review.** Before, a refresh could remove or change backslashes in
  the code a guide shows, or stop at the first difficult guide. Now it keeps every code block, and
  leaves a guide alone when it cannot be sure. One bad guide no longer stops the others.
- **Every earlier version of a guide is kept.** A refresh or a rerun saves the version before it.
  `versions.py` lists them and goes back to one. Before the first change, all your guides are copied
  to one place, once.
- **A rerun reads only the pull request's own changes.** Before, after a merge from the target
  branch, it could read other people's work. If it cannot tell what changed, it says so and stops.
- **The list stops 30 minutes after you last used it,** not 30 minutes after it started. Open guides
  then stay readable, keep what you typed, and show how to start the list again.
- **The list starts again after you opened a guide from another folder.** Only that guide is added,
  not the other pages in its folder.
- **The list never stops another program.** If its port is taken, it uses the next free one.
- **A guide that is updated while you type asks before it reloads.**

If you refreshed guides with version 0.1.0, their code may already be damaged. A check for that
follows. Until then, keep your `.bak` files.
