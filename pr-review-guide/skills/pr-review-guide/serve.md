# Preview server

The guide needs HTTP. A `file://` preview may not run scripts or load Mermaid.

After the HTML is written, start the preview server:

```
python3 serve.py PATH
```

`PATH` is the guide file, or a `reviews/` folder. With a folder, the server
opens `guide.html` when that file exists.

- Binds to `127.0.0.1` and picks a free port unless `--port` is set.
- Prints the URL on stdout.
- Injects a reload script into HTML responses. The file on disk stays unchanged.
- Reloads open pages when a watched guide file changes.
- Stops after 30 minutes. `--minutes` overrides that.
- Serves only localhost.

Run it in the background. Reply with the printed URL.
If a server for that guide is already running, reuse its URL.
Stop it earlier only if the user asks.
