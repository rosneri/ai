# Preview server

Open guides from the list. A guide opened straight from disk is readable, but it saves no marks, questions or place,
and its links into the code go to GitHub. The page says so.

One catalog server serves every local review. After the HTML is written:

```
python3 serve.py [PATH]
```

`PATH` is the guide file that was just written. The printed URL opens that guide. Without `PATH` it opens the list.
The catalog itself is that address without the path, normally `http://127.0.0.1:8765/`.
Agents should read it with `?format=md`. A guide's markdown
view is its URL with `?format=md`. That view keeps the lesson, Mermaid
diagrams, tables, and snippets. Links to other guides in that view also
use `?format=md`. If the catalog is down, start it first.

Each row shows the pull request, its size, its highest risk, the commit, and how far the reader is. "Unknown" stands
where an older guide does not say it. A hidden guide comes back when a second run changes what it says.

The catalog lists guides from `~/pr-review-guides/` and
`~/Developer/tickets/*/reviews/`, or from the folders in the user's `~/.config/pr-review-guide/folders.txt`
([README](../../README.md)), newest first. Reviews that belong to the
same ticket are listed under that one item. Older copies of the same
review sit under that review, newest first, collapsed until opened. When one PR has
several guides, also in different folders, the newest is marked as the current one.
Search matches words in any order in the title, ticket, repository, number, file name and guide header. A new HTML
file in those folders appears without a restart.

A guide from any other folder is added when it is named as `PATH`. Only that guide is
added, not the other pages in its folder. A folder as `PATH` adds the guides in it.

The page has copy buttons for two prompts. The user replaces `WHAT` before pasting:

- New review: one button copies `Write a review guide for:`
- Re-review, on each existing guide: keep that guide, cover only what is new
  unless they ask to redo it from scratch, then `What I want reviewed:`

- Binds to `127.0.0.1` on port `8765`, or on the next free port when another program
  holds that one. `--port` names another first port. Always use the printed URL.
- Prints the URL on stdout.
- Reuses a catalog that is already running, on any port. Replaces it only when it
  comes from an earlier version of this tool. Never stops another program.
- Adds a script and an All guides link to the page. The file on disk stays unchanged.
- Rewrites links to other local guides to `/g/<id>`, and keeps the fragment. A sibling file name such as `guide-empanda-backend-3318.html#suggestions` then opens that guide.
- Reloads an open guide when that file changes. If the reader is typing, the page asks
  first. The catalog list updates when a review is added or changed.
- Stops 30 minutes after the last use. Opening, clicking, scrolling and typing count.
  An open tab does not. `--minutes` overrides that for a new catalog.
- When it stops, open guides stay readable, keep typed text, and show the command
  that starts the catalog again.
- Saves what the reader marks as read, the risks they closed, their questions, their note and their place in `.prg-reader/` next to the guide, one
  file for each PR. It survives a refresh, a rerun, a rebuild, a new file name, a restart and another
  browser. Never edit or delete those files. A mark ends when the code or the words of its item change.
- A click on a link into the code compares the line with the user's copy at that moment. When it is the same, also
  when it moved, the line opens in the editor. When the copy differs, the page opens the line on GitHub.
  A recorded proof that is only in the user's copy opens its `summary.md` in the editor. The list never runs a proof.
  The editor is the one that `finish.py` ran in, or `EDITOR_URL_BASE` (such as `cursor://file`). When it is not
  known, links go to GitHub.
- A file opens in its ticket workspace window: the nearest parent folder that holds
  `<folder>/<folder>.code-workspace`. A workspace file inside a clone is never used, because it can come from
  the pull request. A file outside the user's copy of the guide's repository stays closed.
- Shows every guide in the current design, whatever version wrote it. The file does not change.
- Page code that came in from a pull request is shown as text. The browser is told to run only this
  tool's scripts, to load nothing from the internet and to send nothing out. Other websites can
  neither read nor frame the pages. No test proves this for every case.

Run it in the background. Reply with the printed URL.
Stop it earlier only if the user asks.

## Questions

The reader selects text and presses "Ask more" or Alt+Q, or presses Ask on an item. "Copy for Claude" gives you them with the item, the file and
lines, and the page's address. "Copy for the PR" gives the user the text of a comment, with a link to the lines in the pull
request. The user posts it, not you. A question stays with its item, and is open until the reader closes it. There is
nothing for you to fill in.

## A copy to send

"Copy to send" in a guide downloads the same file that `share.py` makes. The page first says when the code is not public.
