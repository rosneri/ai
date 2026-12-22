# Preview server

The guide needs HTTP. A `file://` preview may not run scripts or load Mermaid.

One catalog server serves every local review. After the HTML is written:

```
python3 serve.py PATH
```

`PATH` is the guide file that was just written. The printed URL opens that guide.
The catalog itself is `http://127.0.0.1:8765/`.
Agents should read `http://127.0.0.1:8765/?format=md`. A guide's markdown
view is its URL with `?format=md`. That view keeps the lesson, Mermaid
diagrams, tables, and snippets. Links to other guides in that view also
use `?format=md`. If the catalog is down, start it first.

The catalog lists guides from `~/pr-review-guides/` and
`~/Developer/tickets/*/reviews/`, newest first. Reviews that belong to the
same ticket are listed under that one item. Older copies of the same
review sit under that review, newest first, collapsed until opened.
Search matches title, ticket, file name, and the guide header. A new HTML
file in those folders appears without a restart.

The page has copy buttons for two prompts. The user replaces `WHAT` before pasting:

- New review: one button copies `Write a review guide for:`
- Re-review, on each existing guide: keep that guide, cover only what is new
  unless they ask to redo it from scratch, then `What I want reviewed:`

- Binds to `127.0.0.1` on port `8765`. `--port` overrides that.
- Prints the URL on stdout.
- Reuses a catalog that is already running. Otherwise it closes an earlier
  guide preview and binds the same port.
- Injects a reload script and an All reviews link. The file on disk stays unchanged.
- Rewrites links to other local guides to `/g/<id>`, and keeps the fragment. A sibling file name such as `guide-empanda-backend-3318.html#suggestions` then opens that guide.
- Reloads an open guide when that file changes. The catalog list updates when
  a review is added or changed.
- Stops after 30 minutes. `--minutes` overrides that.
- Serves only localhost.
- A click on an editor link opens the file in its ticket workspace window. The workspace is the
  nearest parent folder that holds `<folder>/<folder>.code-workspace`. The server runs the CLI of
  the app that owns the link scheme, so the reader does not need `cursor` or `code` on `PATH`.
  Without a workspace or a CLI, the browser follows the link as before.

Run it in the background. Reply with the printed URL.
Stop it earlier only if the user asks.
