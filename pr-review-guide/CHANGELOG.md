# Changes

## 0.3.0

- **A check for damaged guides.** Ask Claude to "check my review guides for damage", or run
  `damage.py`. It compares the code in each guide with the pull request as it was then, and says
  fine, damaged, or cannot tell. It also lists guides that may describe someone else's work.
  Nothing is repaired until you say so.
- **Two pull requests never share a guide.** Each guide records its repository, pull request and
  commit. Pull requests with the same number in two repositories get their own files. An older
  guide is matched when its header is clear. When it is not, Claude asks.
- **The list shows repository, pull request and commit,** and marks the current guide when one pull
  request has several.
- **A refresh no longer moves a guide to the top of the list.**
- **The guide and the list show the version of the tool.**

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

If you refreshed guides with version 0.1.0, their code may already be damaged. Version 0.3.0 has a
check for that. Until then, keep your `.bak` files.
