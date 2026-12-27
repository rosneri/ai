# Rules as regular tests

A rule can be a normal test in the project. It then runs with the other tests, and there is no page.

Use this mode when the user asks for tests, for a rule in the project's own suite, or for no page.
In all other cases, make a page.

## What is different from a page

|                | Page                               | Regular tests                              |
| -------------- | ---------------------------------- | ------------------------------------------ |
| Code that runs | A copy at a fixed commit           | The files that are in the project now      |
| Planted fault  | A changed text in the copy         | A changed function in the test             |
| Stand-ins      | Made for each npm package          | You write them and pass them in            |
| Files          | In `~/rule-checks/`                | In the project                             |
| Result         | `index.html`, `run.json`           | Pass or fail, `summary.md`, `results.json` |
| Good for       | A question that has an answer once | A rule that must stay true                 |

## What you can write in the project

- Only the test files, the helper, the runner script, one command and the exact Bun version.
- Only when the user asked for tests in this project.
- Do not fix or change product code. If a rule is broken, report it. The user decides.
- Use made-up values. Do not put customer records in a test or in a message of `breaks`.
- The test must not reach a network, a database or an AI model. Pass a stand-in to the subject.

## Steps

1. **Do steps 2, 3 and 4 of the check** in [SKILL.md](SKILL.md): the rule, the method, the values.
2. **Copy two files** from `<skill>/scripts/` into one folder of the project, for example `rules/`:
   `rule-test.ts` (the helper) and `run-rule-tests.ts` (the runner). They have no dependencies.
3. **Choose the test runner** (below).
4. **Write `<topic>.rules.test.ts`** near the code or in the same folder.
5. **Run it** and read each state (below). Repair the check, not the code.
6. **Add one command** to the project, and pin Bun.
7. **Run the project's type check, lint and format** on the new files. Change the style of the two
   copied files if the project needs it, not what they do.
8. **Reply** with the rules, the states, the numbers and the files that you added. Say what you did
   not try. Use [result-words.md](result-words.md).

## Choose the test runner

- **`bun test`** is the default. It needs no other package.
- **Vitest on Bun**, if the project already uses Vitest. Its aliases and its jsdom setup then work as
  before: `bun --bun node_modules/vitest/vitest.mjs run <file>`. Do not run `bin/vitest` with Bun: it
  can be a shell script.

The helper imports `test` from `"vitest"`. `bun test` gives its own `test` for that name.
In a project without Vitest, change the name to `"bun:test"` in the helper, and add `@types/bun` if
the project has a type check.

## An example

`src/price.ts` in the project:

```ts
export const LIMIT = 10;
export function price(items: number): number {
  return items > LIMIT ? items - 1 : items;
}
```

`rules/price.rules.test.ts`:

```ts
import { LIMIT, price } from "../src/price";
import { checkRule } from "./rule-test";

const aroundTheLimit = [0, 1, LIMIT - 1, LIMIT, LIMIT + 1, 1000];

checkRule({
  says: "A price is not negative.",
  source: "my guess",
  cases: aroundTheLimit,
  breaks: (cost, items) => (cost(items) < 0 ? `${items} items cost ${cost(items)}` : undefined),
  subject: price,
  faults: {
    "nothing costs less than nothing": (items) => price(items) - 1,
    "a large order is negative": (items) => (items > LIMIT ? -price(items) : price(items)),
  },
  harmless: (items) => (LIMIT < items ? items - 1 : items),
});

checkRule({
  says: "One more item costs more.",
  source: "my guess",
  cases: aroundTheLimit,
  applies: (items) => items > 0,
  breaks: (cost, items) =>
    cost(items) > cost(items - 1)
      ? undefined
      : `${items} items cost ${cost(items)}, and ${items - 1} cost ${cost(items - 1)}`,
  subject: price,
  faults: {
    "each order costs 5": () => 5,
    "the first item is free": (items) => (items === 1 ? 0 : price(items)),
  },
  harmless: (items) => (LIMIT < items ? items - 1 : items),
  open: "Can 11 items cost the same as 10?",
});
```

The first rule holds. The second rule is open: 11 items cost 10, and 10 items cost 10.

## The parts of a rule

- `says`: the rule in one plain sentence. It is the name of the test.
- `source`: a written rule, a ticket, a person, the code, or "my guess".
- `cases`: each combination that you try. For more dimensions, use one `flatMap` in the other.
- `applies`: for "when A, then B", true for the cases with A.
- `breaks`: a text that says what is wrong, or `undefined`. It can be async. The cases run one after the other.
- `subject`: the real code. Give an object of functions if the rule needs more than one.
- `faults`: 2 or more changed subjects. Call the real function in them and change its answer or its input. Each fault must break a case that the real code does not break.
- `harmless`: the same subject in a different form. Do not give the subject itself: that tests nothing.
- `open`: a question for the user, for a rule that today's code breaks.

An error in `breaks` stops the check. For a rule such as "it never crashes", catch the error in `breaks` and give a text.
Each rule has 60 seconds. For more cases, use fewer values ([values.md](values.md)).

## Run them

```
bun rules/run-rule-tests.ts              all rule tests of the project
bun rules/run-rule-tests.ts price refund only files with this text in the path
bun rules/run-rule-tests.ts --runner bun one runner for all files
```

Start it in the root of the project. It finds each `*.rules.test.*` file, but not in `node_modules`,
`dist` or a folder that starts with a dot. The nearest `package.json` that names Vitest runs the file
with Vitest. Without one, `bun test` runs it in the folder of the nearest `package.json`.

It prints the summary and saves `summary.md` and `results.json` in `.rule-tests/`. That folder has its
own `.gitignore`. The exit code is 1 for a broken rule, a check to repair, or a file that did not
run. It is 2 when there is nothing to run.

| State    | Meaning                                                                                                   | The test |
| -------- | --------------------------------------------------------------------------------------------------------- | -------- |
| `holds`  | No case broke the rule, and the check found each planted fault                                            | passes   |
| `open`   | Cases break the rule, and `open` has the question                                                         | passes   |
| `broken` | At least one case breaks the rule                                                                         | fails    |
| `repair` | No case applied, too few or missed faults, a harmful "harmless" change, an error, or an answered question | fails    |

When the user answers an open question, a person changes the code or the rule. Then the test fails
until you remove `open`.

## One command, and an exact Bun version

`package.json`:

```json
{ "scripts": { "test:rules": "bun rules/run-rule-tests.ts" } }
```

With a task runner (moon, Turborepo, Nx, make), add one task with the same command in the root project.
Do not cache it, unless the task lists all the code that the rules read as its input.
The project's normal test command also finds these files, because they are normal tests.

Pin one exact version, with no `^`. Run `bun --version` and use the place that the project already has:

- Bun is the package manager: `"packageManager": "bun@1.5.0"` in `package.json`.
- A different package manager: `bun` as an exact dev dependency (`"bun": "1.5.0"`). It has an install script, and some package managers need permission to run it.
- A tool file, such as `.bun-version`, `mise.toml` or `.prototools`.
