# PR guide

A pull request has a few places where judgment matters, and a lot of noise. The PR guide makes one web page that shows
a reviewer the few: what the pull request does, what could go wrong, which files to read closely and which to skim.
Claude writes the judgment. Sizes, code, line numbers and links come from the pull request by script.

It only reads. It never posts, approves, pushes or runs the pull request's code, and it does not say whether to approve.

![The first screen: what the pull request does, its size, the main risk, where to start and how long it takes](sample/first-screen.png)

![An item in What matters: how certain each claim is, the lines behind it, the code and a diagram](sample/what-matters.png)

These pictures show the guide of a real pull request, [rosneri/proof-recipe #20](https://github.com/rosneri/proof-recipe/pull/20).
The page itself is [sample/guide.html](sample/guide.html). GitHub shows only its code: clone this repository, and open the file in
your browser from there.

## What you need

- macOS or Linux, [Claude Code](https://code.claude.com/docs), Python 3.9 or later, and git.
- For pull requests on GitHub: the [GitHub CLI](https://cli.github.com) `gh`, signed in with `gh auth login`. A branch on your computer
  works without it.
- Good to have: Chrome, Edge or Chromium. It is used without a window to test the diagrams. Without it, the page tests them when you open it.

It does not work yet with Windows, GitLab, Bitbucket or a company's own GitHub server.

## Install

In Claude Code:

```
/plugin marketplace add rosneri/ai
/plugin install pr-review-guide@rosneri
```

Then start Claude Code again, or type `/reload-plugins`.

## Use

| You want                                  | Say to Claude                                                             |
| ----------------------------------------- | ------------------------------------------------------------------------- |
| a guide                                   | "Write a review guide for https://github.com/OWNER/REPO/pull/12"          |
| the guide brought up to date              | the same again. It covers what changed, and your marks and questions stay |
| a guide for a branch without pull request | "Write a review guide for this branch"                                    |
| a code review in the guide too            | "…with suggestions"                                                       |
| all your guides                           | "Show my review guides"                                                   |
| a copy for a colleague                    | "Make a copy of this guide to send", or press "Copy to send" in the guide |
| the guides of an older version refreshed  | "Refresh my review guides"                                                |

Claude answers with an address on your own computer, such as `http://127.0.0.1:8765/g/…`. Open guides from there: only then your
marks, questions and notes are saved. The list stops 30 minutes after you last used it, and starts again when you ask for your guides.

**Links into the code** open in VS Code, Cursor or Windsurf when Claude Code runs in its terminal and you have a copy of the repository.
For another terminal, set `EDITOR_URL_BASE`, such as `export EDITOR_URL_BASE=vscode://file`. Otherwise they go to GitHub.

**In the guide.** Select text and press "Ask more" to write down a question. "Copy for Claude" gives you the questions with their place, to
paste into Claude Code. "Copy for the PR" gives you the text of a comment, with a link to the lines in the pull request. You post it yourself.

**A copy to send** is one file. It opens on any computer, without internet, and leaves out your questions, notes, marks and the paths on
your computer. The tool warns you first when the pull request is private, or when it cannot tell.

**How long and how much.** On average over three runs, a pull request with 9 changed lines took 1.5 minutes and 100,000 tokens. One with
26 files took 7 minutes and 315,000 tokens. 135,000 of those were for a second reader, who checks the claims of every guide that is not
tiny. Each number includes the 35,000 tokens that Claude starts with, once for each reader. Correcting what the second reader finds comes on top.

## Where things are

| What                                      | Where                                                                                          |
| ----------------------------------------- | ---------------------------------------------------------------------------------------------- |
| your guides                               | `~/pr-review-guides/`, or a folder that you name                                               |
| what you marked, asked and noted          | `.prg-reader/` next to the guides                                                              |
| earlier versions of a guide               | `guide-….html.bak`, `guide-….html.2.bak` and so on, next to the guide                          |
| libraries for the diagrams and the colors | `.prg-lib/` next to the guides                                                                 |
| copies to send                            | `to-send/` next to the guides, or your browser's downloads                                     |
| drafts, and code of repositories you lack | `~/.local/state/pr-review-guide/`. It also holds a safety copy of guides from before an update |
| your own folders, when you name them      | `~/.config/pr-review-guide/folders.txt`                                                        |

### Your own folders

The list shows the guides in `~/pr-review-guides/` and in `~/Developer/tickets/*/reviews/`, where `*` is the name of a ticket, for people
who keep a folder for each ticket. To use other folders, write them into `~/.config/pr-review-guide/folders.txt`, one on each line:

```
~/reviews
~/work/*/reviews
```

They take the place of the usual ones. New guides go to the first line without a `*`, or to `~/pr-review-guides/` when each line has one. Guides in a folder with a `*` stand together under that
name. The guides in the usual folders are then not in the list. Move them with everything next to them: `.prg-reader/` holds your marks, and
the `.bak` files are earlier versions.

## Update

```
claude plugin marketplace update rosneri
claude plugin update pr-review-guide@rosneri
```

Then start Claude Code again. To get updates by themselves: `/plugin`, Marketplaces, rosneri, and turn on auto-update.
[CHANGELOG.md](CHANGELOG.md) says what is new. Older guides show in the new design when you open them from the list.

## Remove

```
claude plugin uninstall pr-review-guide@rosneri
claude plugin marketplace remove rosneri
```

The second line removes the whole marketplace, with its other plugins.

A list that is still open stops by itself, 30 minutes after you last used it. Your guides stay. To delete them too, delete the places in
the table above.

## What to know before you trust it

- "Seen in the code" means that Claude names the lines. Look at them when it matters: a guide can be wrong or miss something.
- Your code goes to Claude, as in every use of Claude Code. The page itself sends nothing out and loads nothing from the internet.
- Likely passwords and keys are hidden in the guide. That is a net with holes, not a promise.

## License

There is no license yet. The bundled libraries have their own: [LICENSES.txt](skills/pr-review-guide/vendor/LICENSES.txt).
