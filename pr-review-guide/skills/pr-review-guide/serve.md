# Preview server

The guide needs HTTP. A `file://` preview may not run scripts or load Mermaid.

One catalog server serves every local review. After the HTML is written:

```
python3 serve.py PATH
```

`PATH` is the guide file that was just written. The printed URL opens that guide.
The catalog itself is `http://127.0.0.1:8765/`.

The catalog lists guides from `~/pr-review-guides/` and
`~/Developer/tickets/*/reviews/`, newest first. Search matches title, ticket,
file name, and the guide header. A new HTML file in those folders appears
without a restart.

The page has two copy prompts. The user replaces `WHAT` before pasting:

- New review: `Write a review guide for:`
- Re-review, on each existing guide: keep that guide, cover only what is new
  unless they ask to redo it from scratch, then `What I want reviewed:`

- Binds to `127.0.0.1` on port `8765`. `--port` overrides that.
- Prints the URL on stdout.
- Reuses a catalog that is already running. Otherwise it closes an earlier
  guide preview and binds the same port.
- Injects a reload script and an All reviews link. The file on disk stays unchanged.
- Reloads an open guide when that file changes. The catalog list updates when
  a review is added or changed.
- Stops after 30 minutes. `--minutes` overrides that.
- Serves only localhost.

Run it in the background. Reply with the printed URL.
Stop it earlier only if the user asks.
