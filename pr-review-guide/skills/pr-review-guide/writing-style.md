# Writing style

The reader skims. Write short bullets, in the way of Simplified Technical English (ASD-STE100, a
subset of its rules).

- One idea in a bullet, about 15 words. The point first, then the detail. No paragraph over 2 sentences.
- `Label: value` where it helps: "Risk: double charge on retry".
- Active voice and simple present. One word for one meaning, the same term in the whole guide.
- Simple verbs: "starts", not "kicks off". "Uses the default", not "falls back".
- Repeat the noun when "it" or "this" is not clear. Keep "the" and "a".
- Explain an abbreviation once, or write the words.
- "Must" for a requirement, "can" for an option. Digits for numbers: "3 files".
- Names from the code stay as they are, in `<code>`.
- Do not write "critical", "robust" or "simply". Say what happens.

Bad: "This change moves the permission check from each handler into the gateway, which means that every
handler can now assume the caller is authenticated, but a bypass would expose every route."

Good:

- The permission check moves from each handler to the gateway.
- Risk: a gateway bypass exposes every route.
- Check that each handler keeps its own check until the gateway ships.
