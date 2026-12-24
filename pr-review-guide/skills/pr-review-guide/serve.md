# Preview server

Open guides from the list. A guide opened straight from disk works too, without the list's extras.

One catalog server serves every local review. After the HTML is written:

```
python3 serve.py PATH
```

`PATH` is the guide file that was just written. The printed URL opens that guide.
The catalog itself is that address without the path, normally `http://127.0.0.1:8765/`.
Agents should read it with `?format=md`. A guide's markdown
view is its URL with `?format=md`. That view keeps the lesson, Mermaid
diagrams, tables, and snippets. Links to other guides in that view also
use `?format=md`. If the catalog is down, start it first.

The catalog lists guides from `~/pr-review-guides/` and
`~/Developer/tickets/*/reviews/`, newest first. Reviews that belong to the
same ticket are listed under that one item. Older copies of the same
review sit under that review, newest first, collapsed until opened. When one PR has
several guides, also in different folders, the newest is marked as the current one.
Search matches title, ticket, file name, and the guide header. A new HTML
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
- Adds a script and an All reviews link to the page. The file on disk stays unchanged.
- Rewrites links to other local guides to `/g/<id>`, and keeps the fragment. A sibling file name such as `guide-empanda-backend-3318.html#suggestions` then opens that guide.
- Reloads an open guide when that file changes. If the reader is typing, the page asks
  first. The catalog list updates when a review is added or changed.
- Stops 30 minutes after the last use. Opening, clicking, scrolling and typing count.
  An open tab does not. `--minutes` overrides that for a new catalog.
- When it stops, open guides stay readable, keep typed text, and show the command
  that starts the catalog again.
- Serves only localhost.
- A click on an editor link opens the file in its ticket workspace window. The workspace is the
  nearest parent folder that holds `<folder>/<folder>.code-workspace`. A workspace file inside a clone
  is never used, because it can come from the pull request. The server runs the CLI of
  the app that owns the link scheme, so the reader does not need `cursor` or `code` on `PATH`.
  Without a workspace or a CLI, the browser follows the link as before. A link to a file outside the
  user's copy of the guide's repository stays closed, and the page says so.
- Shows every guide in the current design, whatever version wrote it. The file does not change.
- Page code that came in from a pull request is shown as text. The browser is told to run only this
  tool's scripts, to load nothing from the internet and to send nothing out. Other websites can
  neither read nor frame the pages. No test proves this for every case.

Run it in the background. Reply with the printed URL.
Stop it earlier only if the user asks.
