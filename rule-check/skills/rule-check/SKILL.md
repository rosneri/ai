---
name: rule-check
description: >
  Finds the rules that must always be true in a part of the system, runs the real code on every
  combination of a chosen set of values, and shows each case that breaks a rule on a page with a
  fixed template. Use when the user says "what can we check in X", "check that X", "check rule 2",
  "rule check", "is this always true", "do these two codes agree", or
  "check this component in all its options".
  Also writes the rules as regular tests in the project, run by Bun ("add rule tests", "rules as
  tests", "no page"). The skill reports. It does not fix.
user_invocable: true
arguments:
  - name: target
    description: >
      A part of the system for a survey, or a rule to check ("check that an order has one price",
      "check rule 2").
    required: false
---

# Rule check

Say what must be true, check it against the real code, and say what the check does not cover.
The method comes from [Rattle](https://github.com/anthropics/rattle). The skill does not use Rattle.

## Page or regular tests

- **Page** is the default. The check runs outside the repo, and the result is a page.
- **Regular tests:** use this when the user asks for tests, for the project's own suite, or for no page. Each rule is a normal test in the project, run by Bun. Follow [tests.md](tests.md). The hard rules below also apply.

## Hard rules

- For a page, the repos that you check are read only. Read them with `git archive` and `git show` at a fixed commit. Do not check out, commit, install or write there.
- For regular tests, add only the test files, the helper, the runner, one command and the Bun version, and only when the user asked for them. Change nothing else in the repo.
- Do not read production data or customer records. Use made-up values. If a check needs real data, stop and ask.
- Do not send code, rules or data to an outside service. Do not upload a page: it has code lines.
- The checked code must not reach a network, a database or an AI model. Use a stand-in and list it on the page or in the reply.
- Do not fix the code that you check, in both modes. Report. The user decides.
- Do not put code or examples from a private repo in a public repo.

## UI components

For a visual component ("check this component in all its options"), follow [ui.md](ui.md).
The steps below also apply.

## Two ways to start

### Survey: "What can we check in X?"

1. Read the code of X. Run nothing.
2. Give up to 5 rules, the best first.
3. For each rule give: the rule in one sentence, the reason, the method, the cost of a failure.
4. Say what you did not read. Say what you expect, when you expect a rule to hold.
5. Stop. The user chooses.

### Check: "Check that X" or "check rule 2"

1. **Fix the target.** Record each repo, commit, data file and the environment. Never mix two environments, because ids can differ.
2. **Write the rule** in one plain sentence. Record the source: a written rule, a ticket, a person, the code, or "my guess".
3. **Choose the method** from [methods.md](methods.md).
4. **Choose the values** with [values.md](values.md). Record why each value is there.
5. **Call the real functions.** Do not write the logic again. If you copy or replace a part, put it in the assumptions.
6. **Write the check folder** (below).
7. **Plant at least 2 faults and 1 harmless change** for each rule.
8. **Run:** `node <skill>/scripts/run.mjs <check folder> --open`
9. **Read the result.** If a verdict is `unrun`, `weak` or `empty`, repair the check, not the code.
10. **Write `notes.json`** from the findings, then run again. Each cause key in `run.json` needs its text.
11. **Look at the page** in the dark theme, the light theme and at a width of 375 pixels.
12. **Reply** with the result, the findings and the path of the page. Use [result-words.md](result-words.md).

## The check folder

Put it in the folder of the page: `~/rule-checks/<date>-<name>/check/`. Use `--out` for a different folder.

| File         | What it has                                                                                                              |
| ------------ | ------------------------------------------------------------------------------------------------------------------------ |
| `check.json` | name, title, environment, targets (repo, commit, paths), rules (entry, sentence, source, method, versions, data, faults) |
| `<entry>.ts` | `dimensions` and `run(v)`: the values and the call to the real code                                                      |
| `notes.json` | the words: `simple`, `rules.<id>.findings.<cause>`, `limits`                                                             |

Copy the example in [example.md](example.md) and change it.

A new check needs only the rule, the values and the call to the real code.
`scripts/cases.mjs` does the combinations, the seeded sample, the counts, the small cases and the groups.

### `check.json` settings

- `permittedStandIns`: stand-ins that the checked logic can call. If it calls a different one, the run is `unrun`.
- `realPackages`: npm packages to bundle from the repo's `node_modules`. Use this for a package that the logic depends on, such as a date library.
- `limit` and `seed`: above `limit` cases, the run takes a sample with this seed.
- `data.convert: "sql"`: turns `INSERT` rows into `@data/rules.json`.
- `RULE_CHECK_REPOS` (variable): the folder of the repos. Default `~/Developer`. A repo can also be a full path.
- `RULE_CHECK_ESBUILD` (variable): an esbuild package, if the skill does not find one.
- `RULE_CHECK_EDITOR_URL` (variable): the start of a file link. Default `vscode://file`.

The run needs Node 20 or later or Bun, git, esbuild, and Python 3 for SQL data. A view check also needs playwright with Chromium.
With Bun: `bun --no-install <skill>/scripts/run.mjs <check folder>`. Without `--no-install`, Bun can download the newest esbuild when it finds none.

## A check must be able to fail

- **Planted fault:** a change in the temporary copy that breaks the rule. The check must find a new failing case.
- **Harmless change:** a change in the same place. Each case must keep its outcome.
- **Applied count:** for "when A, then B", count the cases with A. A count of 0 gives the verdict `empty`.
- **Comparison values:** import enum values from the code. Do not type them. A typed `'passed'` never equals `'PASSED'`, and the check then finds nothing.

## The page

Do not write HTML for a run. `render.mjs` puts `run.json` into `template.html`.
The same `run.json` gives the same page. To make an old page with a new template:
`node <skill>/scripts/render.mjs <run.json>`. The fields are in [run-format.md](run-format.md).

## Words for notes.json

- Use short bullets, one idea in each, and simple words.
- Say what each date and number is.
- The simple view has no code names. A person who does not know the system must understand it.
- Keep three things apart: what the check shows, the probable cause, and what is confirmed.
- A check can find a gap or a conflict. It cannot say if a rule is the one that the business wants. A person decides.
- "Two codes, one answer": first ask if the two parts must agree. Two separate products can differ correctly.
- "Short reference": write the reference from the written rule, not from the code. Ask the user to read it.

## Test the skill

`node <plugin>/tests/screens.mjs` tests the view checks.
`node <plugin>/tests/selftest.mjs` uses made-up code. It shows each verdict on a page and refuses mixed environments.
`bun <plugin>/tests/rule-tests.mjs` tests the regular tests in `bun test` and in Vitest. The first two also run with Bun.
