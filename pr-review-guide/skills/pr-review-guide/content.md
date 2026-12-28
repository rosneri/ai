# The draft

A draft is short HTML. `finish.py` turns it into the page. Replace each `…`, and remove what does
not apply. Write `&lt;` for `<` and `&amp;` for `&` in text and diagrams. An arrow `-->` can stay as it is. A link to
an item: give it an `id` (`<article id="matters-lock">`, starting with the name of its part) and write `<a href="#matters-lock">`.

## Shapes

start.py chooses the shape and prints it. The draft has the parts that the shape needs. Another part can be added when it helps.

- **short** (under 20 changed lines): one page that is read in two minutes, 300 words of yours at most, tables included. No paths and no
  diagram. 1 or 2 items in matters with 2 to 4 bullets, and a `<pre>` where code helps. Say in an item when order or timing
  matters. Reviewer comments when there are any. You need these chapters: Places, How you know, Risk, The first
  screen, and in The parts of Detailed only matters, files, missing and, when there are comments, rcomments.
- **documents**: no paths and no diagrams unless they help. Judge what the text says: is it true for the code, does it
  contradict another document, who acts on it. The risk is what goes wrong for somebody who follows the text.
- **removal**: who still uses what is gone (search every name, also in settings and documents), what data, links or settings
  are left behind, and the way back. matters holds each thing that could still need it. api lists the names that others could use.
- **in parts** (over 1,500 changed lines or 60 files): no `matters` and no `files`, but `<section id="part-1" data-part="Payments">`,
  one for each group that is read in one sitting. In each: a `<p>` of what this part does, its items (`<article data-kind>`), its files
  (`<article data-file>` and tables). start.py divides by folder. Divide by topic instead when that reads better: every file still
  stands in one part. The part to read first comes first. The paths and the other parts tell about the whole PR.
- **full**: everything below.

## Places

`data-at` names a place in the code at the PR's commit: `path`, `path:12` or `path:12-20`. Take line
numbers from the file at that commit. `old:path:12-20` is the code from before the PR. When a claim rests
on several places, name them with a comma and a space: `data-at="src/a.ts:12-14, old:src/a.ts:9"`. A `<pre>` takes one, with its lines.
For a file that the PR deletes, only `old:` works.

| You write                              | The page shows                                  |
| -------------------------------------- | ----------------------------------------------- |
| `<pre data-at="src/a.ts:12-20"></pre>` | those lines, as a diff when the PR changes them |
| `<a data-at="src/a.ts:12"></a>`        | a link that opens the line                      |
| `<q>…</q>`                             | words that stand exactly like that in the PR    |

Show 3 to 12 lines, the most telling ones. Never type code into a `<pre>` yourself. A `<q>` can come from the
description, a comment, a commit message or a line that the PR changes. Signs and Markdown in it do not count. For words
from a ticket, a page or a line that the PR does not change, use plain quotation marks and name the source.

## How you know: `data-how`

On every `<article>` (not on `<article data-file>`), every impact row and every bullet in Why this task. Any other `<li>` can
have it too, and needs it when it has `data-at`, except for the notes about a file and in `data-nodes`:

- `said`: the author or the ticket says so, also in a commit, a document or a code comment of the PR. Attribute it.
- `seen`: you saw it in the code. Needs `data-at` with the lines that show it. Those lines alone must
  prove the claim. A line inside a condition or after an early return needs that condition in the claim. Say exactly what they do, and no more: "each", "only", "never", "now" and "in any case" are
  usually too much. "`save` skips drafts" is safer than "only published posts are saved". That something is absent is a
  `guess`, unless the lines are the whole place where it would stand: one function for "`save` does not check the owner",
  the workflow file for "the tests do not run on release". "No test covers it" is a `guess` that names the test files you read, or says that the repository has none.
- `guess`: your inference, and what you know from outside this code, such as how a library works. The default when in
  doubt. Say in the text what it rests on, with the source when you read one.
- `none`: only in Why this task, for "nobody says why".

What the mark covers:

- On an article: the title, and each bullet that has no mark of its own. A bullet that says more than those lines
  show, such as why it matters, gets its own: `<li data-how="guess">`. "Check that …" is advice, and needs none. The page marks "Alternative: …" as
  your inference by itself.
  When the title is a conclusion, mark the article `guess` and the bullets that carry it `seen`, each with its lines.
- On an impact row: the changed name and "Direct", so name the line of the call too. The page marks "Indirect", "Why it is risky" and "What could go
  wrong" as your inference by itself.
- The other parts (paths, first screen, diagrams, tables) sum up what is marked elsewhere. They must not say more than
  those items do, and they say "probably" where it is a guess. A short form of a rule keeps its exception, or says "usually" or "by default".

## Risk: `data-risk`

`high`, `medium`, `low` or `info`: how much breaks, times how hard it is to undo. The page sorts by
it. The script adds the chip and the buttons.

## Human paths: `lesson`, `story`, `technical`

For a reader who knows neither the product nor the code. 3 to 5 steps in each path, 2 when the PR changes under
about 100 lines (what happens today, then what changes and where to look). A step is `<section>` with an `<h2>` title (no number), 2 to 5 short bullets and **one visual**: a diagram, a `mini` or,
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

Each step brings something new. A step that shows the same picture as another one, or says the same, goes.
The last step of a path says what to look at in Detailed.

## The first screen: `tldr`

A reader who sees only this must know what the PR does, its main risk and where to start. The script adds the size,
the reading time and the commit.

- `<p>`: what it does and for whom, in one or two sentences, 60 words at most. No list of files. When the PR also does
  something that matters and that its title does not say, that comes first. Whether it is merged stands above it already.
- `<p data-item="matters-lock">`: the main risk in one sentence, as what goes wrong for whom, in words that the
  first `<p>` explained. When it is a `guess`, say "probably" or "can". The script puts the item's mark behind it. When the
  sentence says more than the item's lines show, give the `<p>` `data-how="guess"`. It is the item with
  the highest risk. When no item is above low: `<p data-item="none">The largest doubt that is left, and why it is small.</p>`, with a link when a low
  item explains it
- `<p data-file="src/a.ts">`: the file to open first, and in a few words why.

## Say a risk once

One item holds the explanation. Everywhere else, write a few words with a link to it, and the page opens the item right
there. So: explain in **matters** (or **risks**). In a path, name the risk in one short bullet with the link.
In the impact table, a row about an item has `data-item` and only 2 cells. In **missing**, link.

## The parts of Detailed

What matters comes first, the background after it. The page puts the parts in order.

**matters**: 3 to 8 `<article>`, fewer for a small PR. `data-kind` is one of Architecture, Business logic, Decision, Critical
path, Process, Risk. In this order: `<h4>` that states the point, 2 to 4 bullets (what changed, why it matters, what to check),
a `<pre data-at>`, a small visual when it is faster to grasp than words, `<details>` with the longer explanation. A Decision names the
alternative and its cost. A probable defect that you notice goes in as a Risk, marked `guess` when you did not prove it.

`data-tests` stands on each article with a high or medium risk: the test that would fail if this breaks,
`data-tests="src/a.test.ts:40"`, or `data-tests="none: read a.test.ts and b.test.ts"` with the places where you looked. Where no
test could show it, such as a text, a process or a decision: `data-tests="not needed: a text"`. Open the
test before you name it: it must check this behavior, not only call the code.

**files**: every file of the PR stands here once. start.py put them where their kind and size suggest. Move them.

- Read closely: rules, permissions, migrations, contracts, concurrency, new abstractions. 3 to 10 files, in a small PR it can be 1. Their order
  is the reading order: what explains the others comes first. The page shows the whole change of each file by itself.

  ```
  <article data-file="src/a.ts">
    <p>Why this file decides the PR, in one sentence.</p>
    <ul>
      <li data-at="src/a.ts:12-20">What to look for in these lines.</li>
    </ul>
  </article>
  ```

  1 to 4 notes. The page puts the code of `data-at` under each. Do not explain an item again: "The lock from <a href="#matters-lock">the first point</a>".

- `<table data-tier="skim">`: wiring, mapping, settings, tests that mirror the logic. One row, one cell: what the file holds,
  so that the reader can check it. "Passes `userId` on to `save`", not "simple change" or "low risk".
- `<table data-tier="skip">`: lockfiles, generated code, pure moves, formatting. One cell: why. Reasons that the script knows are filled in.

`data-file` is a path, or in a table a pattern such as `src/icons/*` for many alike. A pattern includes the folders below it. A file
stands in the most exact row that fits: its own, then the longest pattern. Put `data-unread` on a row when you did not read
what is in it. Generated files do not need it. The page says so there and on the first screen.

**impact**: what the change touches.

- A `flowchart TB` in layers, one `subgraph` each: Triggers, Affected callers, Changed in this PR, Direct
  callees, Data and external. Skip an empty layer. Fewer than 15 boxes. Direct links solid, indirect ones dashed with the word `indirect`.
- Temporal coupling: a `sequenceDiagram` with a lane for each request and the risky window in a `rect rgba(200, 120, 0, 0.15)`.
  When order and timing matter little or not at all, one or two bullets that say why take its place, with their marks:
  `<ul><li data-how="seen" data-at="src/a.ts:12-20">No race: one process writes the file.</li></ul>`.
- The table: one row for each flagged symbol, at most 10. `<tr data-how data-at data-node>`. `data-node` is the id of its box in
  the graph, which gets the links of the row. Leave it out when it has none.
  - The symbol of an item: `data-item="matters-lock"` and 2 cells: the changed name, what it affects (direct and indirect).
  - Any other: `data-risk`, mostly `low` or `info`, because a higher one deserves an item, and 4 cells: the name, what it affects, why it is risky (what fails, for whom, when), what could go wrong
    (the trigger, the failure, how it shows, what to check). No real risk: "Low risk: reason".
- A box without a row can get links too: `<ul data-nodes><li data-node="T1" data-at="src/api.ts:40">Transfer API</li></ul>`.
  In a `sequenceDiagram`, use `data-label` with the exact text of the lane or note, and keep that text short.

**risks**: an `<article>`, without `data-kind`, for each open risk that needs a decision and is not in matters, then
`<h3>Questions for the author</h3>` with `<ul data-asks>`: 2 to 5 questions that the code cannot answer.

**overcomplication** and **overengineering**: two parts about code that could be smaller. Look for both in every full guide,
without being asked. An `<article>`, without `data-kind` and `data-tests`, for each case, at most 5 in a part.

- **overcomplication**: what the PR needs to do, done in a harder way than it needs. A layer or a helper that only passes on,
  state that could be worked out, deep nesting or flags that work against each other, the same thing done twice, own code for what
  the language, a library or this repository already does.
- **overengineering**: built for a need that is not there. An option or a setting that nobody sets, an interface with one
  implementation, a general form with one caller, handling for a case that cannot happen, a hook for later. Search for callers and
  settings before you say that there are none. A need that the description or the ticket names is a need.

Title: what could be smaller. Bullets: **There** (what the code does now), **Simpler** (the smaller form, with the same behavior),
**Cost** (what keeping it costs, and what the smaller form would give up), and a `<pre data-at>`. That it is too much is your
judgment: mark the title `guess`, and the bullets that the lines prove `seen`. `data-risk` is mostly `low` or `info`. A case that
is also a risk stands in matters, and here only a link to it. Code that is only long, or in a style you would not choose, is not a
case. With none, leave no article and say what you looked at: `<section id="overengineering" data-none="Each new option has a caller that sets it."></section>`

**rcomments**: an `<article data-risk data-how data-comment="ID" data-action>` for each thread that a person or a
review bot opened, with the id that start.py printed. Leave out CI noise. When there is nothing else, say so in `data-none`. Title: the point of the comment. Bullets:
**Said** (a short `<q>`), **Meant**, **Relevant** (yes, partly, no, or already done in which commit, with the
reason, checked against the code). `data-action`: `ask`, `do-resolve`, `do-rereview`, `reject` or `none`. For ask and reject,
a `<blockquote>` with a reply that the user could post. With no comments, leave the part empty.

**suggestions**: leave empty, unless the user asked for a code review ([suggestions.md](suggestions.md)).

**missing**: where the PR and what is said about it do not meet. Four lists; start.py leaves out one that the page fills by itself. For one with nothing to say, give the
reason: `<ul data-gap="ticket" data-none="Read. Everything it asks for is there."></ul>`

- `description`: where the description (title and commits too) and the code disagree: said and not done, done and not said, done differently. Not what agrees.
- `ticket`: what the ticket asks for that this PR does not do. When you could not open it, say so.
- `tests`: tests that were removed, switched off or check less, and what is not guarded any more. Also tests that this PR probably
  breaks. start.py lists where to look. The script lists by itself the
  risky items without a test.
- `unread`: files, callers, tests and links that you did not follow, and what that leaves uncertain.

**why**: one bold sentence (20 words at most), then 2 to 4 bullets with `data-how`. Sources in this order:
description, ticket, commits, parent PR. When a ticket is linked, say in `data-ticket` on the section
whether you could open it: `data-ticket="Read."` or `data-ticket="Not opened: no access to Jira here."`

**journey**: one `sequenceDiagram` of a request or a user, end to end. With no user flow, the one system flow
that changes, and a `<p class="note">` that says so.

**arch**: a `flowchart` of the parts that work together when the code runs, new and changed ones colored. **modules**: a
`flowchart` of folders or packages and who imports whom, only when the PR changes that. **data**: an `erDiagram` or
`classDiagram` of changed tables and types, with the migration. **api**: a table of everything others call or set:
endpoints, command options, environment variables, exported functions, events. Give it a header row: Name, What changes, Who uses
it, Breaks someone?
When a part does not apply: `<section id="data" data-none="No table changes. Reads cards only."></section>`

**Extra parts**: `<section id="rollout" data-title="Rollout order">…</section>`, at most 3, only when it makes this PR
clearer: a state machine, a deploy order, a table of settings.

## Diagrams

`<figure><pre class="mermaid">…</pre><figcaption>What it shows</figcaption></figure>`. Where the diagram is the part itself (impact,
journey, arch, data, modules), the bare `<pre class="mermaid">` is enough.

- Draw only what you verified. An inferred link is dashed and says `inferred`. A later phase is dashed.
- One idea in each. Under 8 boxes in an item, under 15 elsewhere.
- Choose the type for the point: `flowchart` for parts and decisions, `sequenceDiagram` for order, `stateDiagram-v2` for
  states, `erDiagram` for tables.
- Quote labels with signs: `A["save(user)"]`. No semicolons in messages. `<br/>` breaks a line in a label.
- Colors: only the classes `:::high`, `:::medium`, `:::low` for risk and `:::changed`, `:::added` for what this PR does. Write no
  `classDef` and no `style`: the page gives the colors, for its light and its dark theme, and explains them under the picture.
- Where Mermaid cannot say it: `<div class="mini"><span class="box changed">A</span><span class="arrow">→</span><span class="box added">B</span><span class="tag">note</span></div>`
