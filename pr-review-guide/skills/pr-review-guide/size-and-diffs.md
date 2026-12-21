# Size block and diff snippets

- **Size block** (TL;DR area): from `git diff --numstat`, sum files and added/removed lines for
  Source, Tests (path conventions above plus `e2e/`, `fixtures/`, `__mocks__/`, `*_test.*`,
  `test_*.py`) and Config/docs/generated. Shares are of added + removed lines, summing to 100.
  Fill every `SIZE_`/`SRC_`/`TEST_`/`OTHER_`/`PCT_`/`NT_` slot (**Without tests** = Source + Config),
  `SIZE_RULE`, and `TEST_FILE_LIST`.
- **Snippets of changed code are real diff hunks**: copy the lines from `gh pr diff` / `git diff`
  verbatim (`+`/`-`/space prefixes and the `@@` line, trimmed), never reconstructed code. The page
  renders them with diff2html, unified or split, and falls back to the plain hunk offline.
