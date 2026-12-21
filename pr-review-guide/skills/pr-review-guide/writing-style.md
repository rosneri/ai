# Writing style for the guide

The reader skims. Every text block is a short list, never a wall of text.

- One idea per bullet, about 15 words max. Break the line after each thought.
- No paragraph longer than 2 short sentences. When in doubt, make it bullets.
- Use `label: value` where it helps: `Risk: double charge on retry`, `Check: lock order`.
- Lead each bullet with the point, then the detail. Plain words, no filler.
- Applies everywhere: TL;DR, Why this task, impact notes, What matters bullets and Details, Risks,
  questions for the author, Not read, Safe to skip.

Bad: "This change moves the permission check from each handler into the gateway, which means that
every handler can now assume the caller is authenticated, but it also means a bypass would expose
every route."

Good:

- Permission check moves into the gateway.
- Handlers can now assume an authenticated caller.
- Risk: a gateway bypass exposes every route.

The template renders these slots as bullet lists and keeps line breaks. It also splits any paragraph
of 3+ sentences into bullets as a safety net, but write bullets yourself.
