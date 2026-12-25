# The draft

A draft is short HTML. `finish.py` turns it into the page. Replace each `…`, and remove what does
not apply. Write `&lt;` for `<` and `&amp;` for `&` in text and diagrams. An arrow `-->` can stay as it is. A link to
an item: give it an `id` (`<article id="matters-lock">`, starting with the name of its part) and write `<a href="#matters-lock">`.

## Places

`data-at` names a place in the code at the PR's commit: `path`, `path:12` or `path:12-20`. Take line
numbers from the file at that commit. `old:path:12-20` is the code from before the PR. When a claim rests
on several places, name them with a comma: `data-at="src/a.ts:12-14, old:src/a.ts:9"`. A `<pre>` takes one.

| You write                              | The page shows                                  |
| -------------------------------------- | ----------------------------------------------- |
| `<pre data-at="src/a.ts:12-20"></pre>` | those lines, as a diff when the PR changes them |
| `<a data-at="src/a.ts:12"></a>`        | a link that opens the line                      |
| `<q>…</q>`                             | words that stand exactly like that in the PR    |

Show 3 to 12 lines, the most telling ones. Never type code into a `<pre>` yourself. A `<q>` can come from the
description, a comment, a commit title or a line that the PR changes. Signs and Markdown in it do not count. For words
from a ticket, a page or a line that the PR does not change, use plain quotation marks and name the source.

## How you know: `data-how`

On every `<article>`, every impact row and every bullet in Why this task. Any other `<li>` can have it too:

- `said`: the author or the ticket says so, also in a commit, a document or a code comment of the PR. Attribute it.
- `seen`: you saw it in the code. Needs `data-at` with the lines that show it. Those lines alone must
  prove the claim. Say exactly what they do, and no more: "each", "only", "never", "now" and "in any case" are
  usually too much. "`save` skips drafts" is safer than "only published posts are saved". That something is absent is a
  `guess`, unless the lines are the whole place where it would stand: one function for "`save` does not check the owner",
  the workflow file for "the tests do not run on release". "No test covers it" is a `guess` that names the test files you read.
- `guess`: your inference, and what you know from outside this code, such as how a library works. The default when in
  doubt. Say in the text what it rests on, with the source when you read one.
- `none`: only in Why this task, for "nobody says why".

What the mark covers:

- On an article: the title, and each bullet that has no mark of its own. A bullet that says more than those lines
  show, such as why it matters, gets its own: `<li data-how="guess">`. "Check that …" is advice, and needs none. The page marks "Alternative: …" as
  your inference by itself.
  When the title is a conclusion, mark the article `guess` and the bullets that carry it `seen`, each with its lines.
- On an impact row: the changed name and "Direct". The page marks "Indirect", "Why it is risky" and "What could go
  wrong" as your inference by itself.
- The other parts (paths, TL;DR, diagrams, tables) sum up what is marked elsewhere. They must not say more than
  those items do, and they say "probably" where it is a guess.

## Risk: `data-risk`

`high`, `medium`, `low` or `info`: how much breaks, times how hard it is to undo. The page sorts by
it. The script adds the chip and the buttons.

## Human paths: `lesson`, `story`, `technical`

For a reader who knows neither the product nor the code. 3 to 5 steps in each path, 2 when the PR changes under
about 100 lines (what happens today, then what changes and where to look). A step is `<section>` with an `<h2>` title (no number), 2 to 5 short bullets and **one visual**: a diagram or,
in story and technical, a `<pre data-at>`. The paths teach. They do not list everything that Detailed holds.

- **lesson** builds the ground: the parts a reader must know, what happens today, what this PR adds and
  does not add, the new rules (at most 3), where to look. Plain names first: account, request, job. A
  code name comes after the picture that explains it.
- **story** follows one real case from the ticket, the PR or a caller: how it starts, how it should end,
  what this PR does in it, the one risky moment, the code for that moment. For a tool or a library, the user is the
  developer who runs it. With nobody in it, follow the one system flow that changes, and say so.
- **technical** names files and functions: what each changed file does, the decision, what is written and in
  what order, the one failure the code can cause, the files to read. A plain sentence first, then the
  names, with a link or a short `<pre data-at>`.

The last step of a path says what to look at in Detailed.

## The parts of Detailed

**tldr**: 3 to 6 bullets. What changes, for whom, the biggest risk, how much attention it needs. For a merged or closed
PR, say so first: the guide then explains what went in.

**why**: one bold sentence (20 words at most), then 2 to 4 bullets with `data-how`. Sources in this order:
description, ticket, commits, parent PR. When a ticket is linked, say in `data-ticket` on the section
whether you could open it: `data-ticket="Read."` or `data-ticket="Not opened: no access to Jira here."`

**journey**: one `sequenceDiagram` of a request or a user, end to end. With no user flow, the one system flow
that changes, and a `<p class="note">` that says so.

**impact**: what the change touches.

- A `flowchart TB` in layers, one `subgraph` each: Triggers, Affected callers, Changed in this PR, Direct
  callees, Data and external. Skip an empty layer. Fewer than 15 boxes. Color boxes by risk with the
  classes below. Direct links solid, indirect ones dashed with the word `indirect`.
- Temporal coupling: a `sequenceDiagram` with a lane for each request and the risky window in a `rect`.
  When order and timing matter little or not at all, write one or two bullets instead that say why, with their marks:
  `<ul><li data-how="seen" data-at="src/a.ts:12-20">No race: one process writes the file.</li></ul>`.
- The table: one row for each flagged symbol, at most 10. `<tr data-risk data-how data-at data-node>` with 4
  cells: the changed name, what it affects (direct and indirect), why it is risky, what could go wrong.
  `data-node` is the id of its box in the graph, which gets the links of the row. Leave it out when it has none.
  Why it is risky: what fails, for whom, under which condition, then what hides it or blocks a way back.
  What could go wrong: 1 to 3 cases, each with the trigger, the failure, how it shows (error, wrong
  data, silent) and what to check. No real risk: one bullet, "Low risk: reason".
- A box without a row can get links too: `<ul data-nodes><li data-node="T1" data-at="src/api.ts:40">Transfer API</li></ul>`.
  In a `sequenceDiagram`, use `data-label` with the exact text of the lane or note, and keep that text short.

**matters**: 3 to 8 `<article>`, fewer for a small PR. `data-kind` is one of Architecture, Business logic, Decision, Critical
path, Process, Risk. In this order: `<h4>` that states the point, 2 to 4 bullets (what changed, why it matters, what to check),
a `<pre data-at>`, one small visual, `<details>` with the longer explanation. A Decision names the
alternative and its cost. A probable defect that you notice goes in as a Risk, marked `guess` when you did not prove it.

Say a thing once. **matters** holds the points to judge, and explains them. The impact table only shows how far a change
reaches: when a row has an article, keep the row to a few words: its third cell is only the link to it, and its fourth
is one case in one sentence. **risks** holds only what stands in neither.

**files**: every file of the PR stands in one table. start.py put them where their kind and size suggest. Move them, and give
the reasons. The script adds the first cell, the file. You write the others.

- `close` (File, Why, Look for): rules, permissions, migrations, contracts, concurrency, new abstractions. 3 to 10 files. In a small PR it can be 1.
- `skim` (File, Why it is low risk): wiring, mapping, settings, tests that mirror the logic.
- `skip` (File, Why it is safe): lockfiles, generated code, pure moves, formatting.

`data-file` is a path, or a pattern such as `src/icons/*` for many alike. A pattern includes the folders below it. A file
stands in the most exact row that fits: its own, then the longest pattern.

**arch**: a `flowchart` of the parts that work together when the code runs, new and changed ones colored. **modules**: a
`flowchart` of folders or packages and who imports whom, only when the PR changes that. **data**: an `erDiagram` or
`classDiagram` of changed tables and types, with the migration. **api**: a table of everything others call or set:
endpoints, command options, environment variables, exported functions, events. Give it a header row: Name, What changes, Who uses
it, Breaks someone?
When a part does not apply: `<section id="data" data-none="No table changes. Reads cards only."></section>`

**risks**: an `<article>`, without `data-kind`, for each open risk that needs a decision and stands nowhere else, then
`<h3>Questions for the author</h3>` with 2 to 5 questions that the code cannot answer.

**rcomments**: an `<article data-risk data-how data-comment="ID" data-action>` for each thread that a person or a
review bot opened, with the id that start.py printed. Leave out CI noise. Title: the point of the comment. Bullets:
**Said** (a short `<q>`), **Meant**, **Relevant** (yes, partly, no, or already done in which commit, with the
reason, checked against the code). `data-action`: `ask`, `do-resolve`, `do-rereview`, `reject` or `none`. For ask and reject,
a `<blockquote>` with a reply that the user could post. With no comments, leave the part empty.

**suggestions**: leave empty, unless the user asked for a code review ([suggestions.md](suggestions.md)).

**Extra parts**: `<section id="rollout" data-title="Rollout order">…</section>`, at most 3, only when it makes this PR
clearer: a state machine, a deploy order, a table of settings.

**notread**: files, callers, tests and links you did not follow, and what that leaves uncertain.

## Diagrams

`<figure><pre class="mermaid">…</pre><figcaption>What it shows</figcaption></figure>`

- Draw only what you verified. An inferred link is dashed and says `inferred`. A later phase is dashed.
- One idea in each. Under 8 boxes in an item, under 15 elsewhere.
- Choose the type for the point: `flowchart` for parts and decisions, `sequenceDiagram` for order, `stateDiagram-v2` for
  states, `erDiagram` for tables.
- Quote labels with signs: `A["save(user)"]`. No semicolons in messages. `<br/>` breaks a line in a label.
- Colors, always with dark text:
  `classDef high fill:#ffc9c9,stroke:#cf222e,color:#1f2328` · `classDef medium fill:#ffec99,stroke:#9a6700,color:#1f2328` ·
  `classDef low fill:#b2f2bb,stroke:#1a7f37,color:#1f2328` · `classDef changed stroke-width:3px` ·
  `classDef added fill:#d0ebff,stroke:#0969da,color:#1f2328`
- Where Mermaid cannot say it: `<div class="mini"><span class="box changed">A</span><span class="arrow">→</span><span class="box added">B</span><span class="tag">note</span></div>`
