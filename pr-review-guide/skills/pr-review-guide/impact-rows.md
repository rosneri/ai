# Impact rows: why it is risky

The "Why it is risky" column explains the risk. It does not only say what changed.
Write the "Why it is risky" cell as a short list, in this order:

1. **Risk:** one sentence (STE, 20 words at most). Say what can fail, for whom, and under which condition.
2. **Hard to notice or undo:** what hides the failure or blocks a rollback.
   Use blast radius, reversibility, and ordering or timing.
3. **Snippet:** the 3–12 lines that show the cause, as a diff hunk. Put it in the **Go to** cell,
   under the Open file and Review buttons. It is not part of the "Why it is risky" cell.

If a row has no real risk, write one bullet: `Low risk: <reason>` (for example, "Low risk: optional
argument, all callers unchanged").

Example:

- Risk: a retry can charge the user twice when the first call times out after Stripe accepts it.
- Hard to notice: no error is logged. Undo needs a manual refund.
- Go to cell: Open file, Review, and the retry loop without an idempotency key.

Temporal-coupling items follow the same rule. State the risky window, who is affected, and how
to detect or undo the failure. Mark inferred items `inferred`.

## What could go wrong

A separate column, next to "Why it is risky". Write 1–3 concrete failure scenarios as STE bullets.
Each scenario has three parts: the trigger, the failure, and the visible effect.

- Example: "A transfer runs during card reissue. Two users hold one card reference. A payout goes to the wrong user."
- Add how it shows up: error, wrong data, or silent.
- Add what to check or test to rule it out (for example, "Test: run a transfer during reissue").
- Start an inferred scenario with an `inferred` chip. Do not state a guess as a fact.

The same list can go in `<ul class="wrong">` inside the node's `.jump` line. The node popover then
shows it with the Open file and Review buttons.
