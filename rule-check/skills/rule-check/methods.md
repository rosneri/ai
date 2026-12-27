# Methods

`run(v)` returns `{ applies, holds, expected, did, cause }`. It can also return:

- `unit`: the thing that failed, for example one price list in one region. Each finding lists its units.
- `first`, `second`: two answers. The page shows them as a table of answers.
- `visual`: a picture for the smallest case (see below).

| Method                | The question                                                       | Use it for                                   | From Rattle                       | The map on the page |
| --------------------- | ------------------------------------------------------------------ | -------------------------------------------- | --------------------------------- | ------------------- |
| Always true           | Does the answer always obey this rule?                             | One function or one table of rules           | `ensures` contracts               | grid                |
| Always an answer      | Does each input get an answer, with no crash and no endless loop?  | Parsers, rule lookup, status maps            | `#[total]`, `#[never_panics]`     | grid                |
| Two codes, one answer | Do two parts agree on the same fact?                               | Logic in two services or two screens         | Three zlib versions, one contract | table of answers    |
| Short reference       | Does the code agree with a short, slow, clear version?             | Complex logic with a short written rule      | The 500-line zlib decoder         | table of answers    |
| Allowed answers       | Is the answer in the set that we permit?                           | More than one answer is correct              | The ray tracer's set of results   | grid                |
| There and back        | Do we get the same thing after two conversions?                    | Mappers, forms, money, time zones            | The zlib round trip               | `beforeAfter`       |
| What it needs         | Does each caller give the function what it expects?                | A function that trusts its input             | `requires` contracts              | `callers`           |
| Every path            | Can a sequence of actions reach a bad state?                       | Order status, payments, task lists           | Invariants on types and loops     | `states`            |
| Order of effects      | Is the order of external actions safe if one fails, or runs twice? | Payments, messages, two systems              | `replace/durable`                 | `timeline`          |
| Guard the guess       | If the AI gives any answer, can a wrong result get out?            | Each step where a model decides              | The compressor's guess            | `flow`              |
| Old and new           | Which cases change their answer between two commits?               | A refactor or a rule change                  | A new version, same contract      | table of answers    |
| On every view         | Does the component look right with each option?                    | Visual components ([screens.md](screens.md)) | None                              | grid and pictures   |

The `method` text in `check.json` must be the name in this table. It selects the map.

## One small example of each

**Always true.** Rule: "A price is not negative." `holds: price(v.n) >= 0`.

**Always an answer.** Rule: "Each status has a label." Call the map inside `try`. `holds: label !== undefined`.
For an endless loop, the run stops after `timeoutSeconds` and the verdict is `unrun`.

**Two codes, one answer.** `first: serverAnswer`, `second: screenAnswer`, `holds: first === second`.
Put the names in `answersTitles` of the rule.

**Short reference.** As above, with `second` from your reference. The reference comes from the written rule.

**Allowed answers.** `holds: ['pay', 'send to a person'].includes(answer)`.

**There and back.** `holds: load(save(x)) === x`.
`visual: { type: 'beforeAfter', before, after, lost }`

**What it needs.** One dimension is the caller, one is the input. `holds` is true when the need is met.
`visual: { type: 'callers', needs: ['a list'], callers: [{ name, met: [true] }] }`

**Every path.** The dimensions are `step1`, `step2`, `step3`. Each value is an action or "nothing".
Run the actions in order. `holds` is false at a state that must not exist.
`visual: { type: 'states', states, edges: [{ from, action, to }], path: [{ state }, { action, state }] }`

**Order of effects.** The dimensions are the step that fails, and the number of runs. Use stand-ins that record each call.
`visual: { type: 'timeline', lanes: ['Bank', 'Database'], events: [{ lane, label, failed }] }`

**Guard the guess.** The model is a stand-in. One dimension has all answers that the model can give, with malformed ones.
`visual: { type: 'flow', steps: [{ name, text, bad }] }`. Say how many bad answers each guard stops.

**Old and new.** Give the rule two `versions`, one for each commit. The page says if each case has the same outcome.
The runner has one code folder for each run, so it cannot show the two answers side by side. For a table of
answers, copy the old function into the check from `git show`, and name the copy in the assumptions.

## Limits of these methods

- A finite set of values is not a proof. A value that you did not try can break the rule.
- A stand-in has the behaviour that you gave it. The real system can behave differently.
- "Every path" covers paths up to the number of steps that you chose. Say that number.
