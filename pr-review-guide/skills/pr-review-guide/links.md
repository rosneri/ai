# File links

Every file mention in the guide is `<a class="file" href="EDITOR_BASE + ABS_PATH + :LINE">`.

## Editor

`EDITOR_BASE` depends on the editor. Pick it in this order: the user's request, `$EDITOR_URL_BASE`
if set (the evolve overlay can set a default), then `$TERM_PROGRAM`, `$CURSOR_TRACE_ID` or
`$VSCODE_*` hints. If it is still unknown, do not ask: link to GitHub, and say so in the header.

| Editor          | `EDITOR_BASE`            |
| --------------- | ------------------------ |
| VS Code         | `vscode://file`          |
| VS Code Insider | `vscode-insiders://file` |
| Cursor          | `cursor://file`          |
| Windsurf        | `windsurf://file`        |

`ABS_PATH` already starts with `/`, so the result is `vscode://file/Users/me/repo/a.ts:67`. A
double slash (`vscode://file//Users/...`) does not open; strip the extra slash when joining.
Line is optional (add `:1` for whole files). URL-encode spaces in paths. Mention the editor used
in the page header.

## Absolute path

Take it from the local checkout root: `git rev-parse --show-toplevel` in the current directory if
it is that repo, otherwise a clone whose `origin` matches in common locations (`~/Developer`,
`~/code`, ticket worktrees). Without one, link to GitHub. If the checked-out branch is not
the PR head, say so (line numbers refer to the head SHA; never `gh pr checkout` over the user's
tree).

## Verify, then fall back

Before rendering, check that every linked path exists on disk (`test -f`). For any that does not,
or when there is no local clone, link to GitHub instead:
`https://github.com/<owner>/<repo>/blob/<head-sha>/<path>#L<line>`, and note in the header which
links are GitHub links.

## Go-to buttons in Change impact and risk

Every item there (each blast-radius graph node, each table row, each temporal-coupling item) gets
an **Open file** button (editor link at the coupling point, same path check and GitHub fallback as
above) and, when the file has a row in the Files section, a **Review** button linking to that
row's id `f-<slug>` (path lowercased, non-alphanumeric runs replaced by `-`). Graph nodes and
temporal items have no clickable target of their own, so list them under the diagram as
`<div class="jump" data-node="MERMAID_ID"><b>Name</b> <span class="acts">…</span></div>`
(`data-label="visible text"` instead for sequence-diagram actors and notes). The page overlays a
⋯ button on that node with a popover of the same links; the line stays as the no-JS and print fallback; table rows get the buttons in the Go
to column. A file with no Files row gets only **Open file**.

## Ticket workspace link

Set `WORKSPACE_FILE` to the absolute path of `<ticket folder>/<folder name>.code-workspace` (for
example `/Users/me/Developer/tickets/DEV-1-slug/DEV-1-slug.code-workspace`). It starts with `/`.

- Check that the file exists. If it does not, fill `{{WORKSPACE_LINK}}` with an empty string.
- Check that the workspace includes `plan`, `reviews` and the repo worktrees. Say so in the header
  if a folder is missing.
- Fill `{{WORKSPACE_LINK}}` with `<a class="btn" href="EDITOR_BASE + WORKSPACE_FILE">Open ticket workspace</a>`
- Use the chosen `EDITOR_BASE`, for example `cursor://file`. One slash after `file`.
- File links keep the form `EDITOR_BASE + ABS_PATH + :LINE`. In a guide served by
  [serve.py](serve.py), a click opens the workspace window, or reuses it, and then opens the file.
  The reader does not open the workspace first.
