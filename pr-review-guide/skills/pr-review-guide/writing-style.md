# Writing style for the guide

The reader skims. Every text block is a short list, never a wall of text.
The text follows the writing rules of Simplified Technical English (ASD-STE100).
This is a subset of the rules. It is not a check against the full STE dictionary.

## Bullets first

- Write one idea per bullet, about 15 words at most. Break the line after each thought.
- Do not write a paragraph longer than 2 short sentences. If in doubt, use bullets.
- Use `label: value` where it helps: `Risk: double charge on retry`.
- Put the point first, then the detail.
- This applies to every block: Human lesson and story steps, TL;DR, Why this task (the summary is 1 short sentence), impact notes,
  What matters bullets and Details, Risks, questions for the author, Not read, Safe to skip.
- Human mode: first steps use plain names. A code name comes after the picture that explains it.

## STE rules to follow

- Sentences: 20 words at most. Descriptions: 25 words at most. One idea in each sentence.
- Voice and tense: use the active voice. Use the simple present tense for facts.
- Words: use one word for one meaning. Use the same term for the same thing in the whole guide.
- Verbs: use simple verbs. Do not use phrasal or idiomatic verbs ("kicks off", "falls back").
  Write "starts", "uses the default" instead.
- Nouns: avoid a verb ending in -ing used as a noun when a plain noun or verb is clearer.
- Abbreviations: define each one on first use, or write the full word.
- Articles: keep "the" and "a". Do not drop them to save words.
- Pronouns: do not use "it", "this" or "they" when the noun is not clear. Repeat the noun.
- Instructions: use the imperative, one instruction in each sentence.
  Example: "Check that the timeout also applies to the retry."
- Requirements and options: use "must" for a requirement. Use "can" or "may" for an option.
- Numbers: write digits ("3 files", "2 retries").
- Identifiers and code: keep them verbatim, in `code`. Do not translate or reword them.

When the bullet rule and an STE rule differ, the stricter limit wins.

## Example

Bad: "This change moves the permission check from each handler into the gateway, which means that
every handler can now assume the caller is authenticated, but it also means a bypass would expose
every route, so we should be careful when rolling it out."

Good:

- The permission check moves from each handler to the gateway.
- Each handler can assume the caller is authenticated.
- Risk: a gateway bypass exposes every route.
- Check that each handler keeps its own check until the gateway ships.

The template shows these slots as bullet lists and keeps line breaks. It also splits a paragraph of
3 or more sentences into bullets as a safety net. Write the bullets yourself.
