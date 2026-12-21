# Size block and diff snippets

- **Size block** (TL;DR area): from `git diff --numstat`, sum files and added/removed lines for
  Source, Tests (path conventions above plus `e2e/`, `fixtures/`, `__mocks__/`, `*_test.*`,
  `test_*.py`) and Config/docs/generated. Shares are of added + removed lines, summing to 100.
  Fill every `SIZE_`/`SRC_`/`TEST_`/`OTHER_`/`PCT_`/`NT_` slot (**Without tests** = Source + Config),
  `SIZE_RULE`, and `TEST_FILE_LIST`.
- **Snippets of changed code are real diff hunks**: copy the lines from `gh pr diff` / `git diff`
  verbatim (`+`/`-`/space prefixes and the `@@` line, trimmed), never reconstructed code. The page
  renders them with diff2html, unified or split, and falls back to the plain hunk offline.

Set `data-file="<path>"` on every diff `<code>`: its extension picks the highlighting language
(diff2html with highlight.js; token colors follow the page theme). Non-diff snippets use
`data-lang="ts|py|sql|json|..."`.

The size bar writes `Source: N files, +A / -D` (and Tests, Config) on its segments; a label that does
not fit moves below the bar with a leader. Wherever the guide shows line counts, wrap them as
`<span class="add">+A</span> / <span class="del">-D</span>` (green and red).
