# Changes

## 0.9.0

- A guide looks hard at a function that the pull request reuses for another flow: whether both flows need it for the same reason,
  what the new flow gets that was meant for the old one, and whether it now asks who calls it. Mixed concerns stand in What matters,
  with another way to write it.
- Two new parts, **Overcomplication** and **Overengineering**: what is done in a harder way than it needs, and what is built for a
  need that is not there, each with the smaller form. A guide that finds none says what it looked at.

## 0.8.1

What the first tests on a Mac, in Firefox and in Safari's engine found.

- The list starts at once on a Mac. It asked the network for the computer's name first, which could take half a minute.
- In Firefox, the keyboard goes on where it was after you add a question. The question box opened again.
- In Safari, a guide no longer reports a layout error while diagrams and code appear.

## 0.8.0

Other people can use the PR guide, and you can hand a guide on.

- **A copy to send:** one file that opens on any computer, with its diagrams and code, without internet. It leaves out your
  questions, notes and marks, and the paths on your computer. Links go to GitHub. You are warned first when the pull request
  is private, or when that is not known. Press "Copy to send" in a guide, or ask Claude.
- **Questions ready for the pull request:** "Copy for the PR" gives you the text of a comment, with a link to the lines in the
  pull request. The button for Claude is now called "Copy for Claude". Questions that the guide would ask the author can join your list.
- **A link to the recorded proof,** when the pull request links to one, holds one, or when one of its commits was recorded in
  your copy of the code. A click on one in your copy opens its summary in your editor.
- **Your own folders:** write them into `~/.config/pr-review-guide/folders.txt`. Without that file nothing changes.
- **A [README](README.md)** for somebody who has never seen the tool, with the guide of a real pull request.
- Links to code that is only on your computer also work with the keyboard.
- Looking again at a pull request that did not change leaves the guide where it is in the list, and makes no version of it.
- In the table of changes, "Seen in the code" stands at the change it is about, not at the risk.

## 0.7.0

A guide says first what decides the review, and it is as long as the pull request needs. The first rerun of a
guide from version 0.6.0 fills in what that version did not tell. Your marks and questions stay.

- **The first screen is enough to begin:** what the pull request does, its size without generated files, the
  main risk, where to start and how long it takes.
- **What matters comes before the background,** the highest risks first. A risk is explained once. A link to it from
  elsewhere opens it right there, and your place on the page stays.
- **Files to read closely show their code,** with notes on the lines that decide, in the order that explains best.
  Lines that only moved are marked. Moved lines with another indentation are called out, because a condition around
  them can be gone.
- **Risks say which test holds them, or that none does.** Tests that were removed, switched off or check less are listed.
- **"What is missing" compares the pull request with its description and its ticket,** and says what Claude did not read.
- **The guide fits the pull request.** Under 20 changed lines it is one page that is read in two minutes. A very large one is
  divided into parts. Documents and removals get the parts that help there.
- **A last screen shows what is still open:** risks you did not close, files you did not read, your questions, and a
  note of your own. The guide never says whether to approve.
- **The list helps to choose:** pull request, size, highest risk, how far you are, search in any order of words. Hide a
  guide you are done with. It comes back when what it says changes.
- **Every page meets WCAG 2.2 AA,** in light and dark, works with the keyboard alone and in a narrow window.
- The browser's Back, a reload and an update of the guide bring you to the same lines, not to the top.
- A pull request of 300 files is read in 11 seconds instead of 38.

What a guide costs: about 103,000 tokens and a minute and a half for a pull request with 9 changed lines (three runs), instead of
150,000 and five minutes with version 0.1.0 (one run). For one with 26 files it is more than before: about 179,000 to write
(three runs) and 134,000 for the second reader (one run), instead of 133,000 in all. The second reader is worth it: it
corrected 7 statements in that guide, and 18 in one about 78 files. After that, another reader found none of the 41
"seen in the code" claims of the larger one false.

## 0.6.0

You can see what to trust in a guide, and come back to it after new commits. The first rerun of a guide
from an earlier version reads the whole pull request and writes the guide again. Your questions stay.

- **Sizes, code, line numbers and links come from the pull request by script,** never from the model's
  memory. Claude writes a short draft, and the tool makes the page from it.
- **Every guide is checked before you get it.** Parts filled, quotes exact, links valid, every file listed,
  every diagram drawn. When something is wrong and cannot be fixed, the guide says "not complete" and why.
- **You see how certain each claim is:** the author says so, seen in the code, or inferred by Claude. "Seen
  in the code" always names its lines, and a second reader checks these claims before you get the guide.
- **A rerun covers only what changed in this pull request,** also after a merge from the target branch, a
  rebase, a force-push or a new target branch. It also reads new comments and an edited description.
- **You see what is new since you last read,** at the top and at each item, until you mark it as read.
- **Mark files and items as read.** Marks, questions and your place are kept next to the guide. They stay
  after a refresh, a rerun, a rename and a restart, in every browser on your computer.
- **A question is open until you close it.**
- **A code link opens the right line in your editor,** when your copy has the same code there. Otherwise it
  opens GitHub. Links to code that was removed show the version before the change.
- **It works with the pull request you have:** open, draft, merged, closed, from a fork, private, or a
  branch that has none yet. When it cannot be read, nothing is written, and Claude says why.
- **Agents read a guide as Markdown** in the order of the page, with links to each item.
- A guide that you open straight from disk is readable, and says that marks and questions are saved only
  when you open it from the list.

Making a guide costs more than before, because of the second reader. For a pull request with 14 changed lines it
is about 160,000 tokens instead of 120,000, for one with 26 files about 215,000 instead of 133,000. It takes as
long as before. These numbers are from one to three runs each.

## 0.5.0

The controls of a guide work, and nothing is cut or blank on paper. Refresh your guides to get this
in guides that you open straight from disk. The list shows it in every guide.

- Back and Next stay on the screen in every window size, and the whole step scrolls with the page.
- Lesson, Story, Technical and Detailed are one row of buttons.
- The browser's Back and Forward go through the steps and sections, and a reload stays where you were.
- The size bar shows its parts. A box in a diagram opens its links.
- Copy on a diff can be clicked, and gives the code after the change, without the old lines.
- "Go to" on a question opens the right view. A question stays with its item after a rerun or a
  rebuild. When the place is not certain it says "Check the place". Your older questions stay.
- Escape keeps a half-typed question, Edit has Cancel, and all questions can be copied again.
- Focus mode follows the contents, the links and the browser's Back, and ends when you change the view.
- Print draws every diagram, in light colors, with all steps, whole tables and whole lines of code.
  Afterwards the page is as it was.
- A guide says which parts it does not have because it was made by an earlier version.
- `template.html` now holds only the content to fill in, a sixth of what Claude had to read before.

## 0.4.0

- **A pull request gets no control through its guide.** Page code from a pull request is shown as text
  and never runs. The page loads nothing from the internet and sends nothing out. This holds for every
  guide you open from the list, and for new and refreshed guides opened from disk.
- **Guides work without internet.** The libraries for diagrams and diffs come with the tool. For guides
  opened from disk they are in a `.prg-lib` folder next to the guide.
- **File links open only in your own workspace,** never in one that came with the pull request, and only
  files in your copy of the guide's repository.
- **Likely passwords and keys are replaced by a "hidden" mark,** and the guide says that the pull request
  contains one.
- **Orders to an AI in a pull request are reported,** not followed.
- **Other websites cannot read your guides** from the list.
- **Guides opened from the list always have the current design.** Their files do not change.

This is tested with hostile pull requests in a real browser. No test proves it for every case.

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
