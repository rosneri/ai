# Suggestions: a code review in the guide

Only when the user asks for a code review, suggestions or bugs, on a new guide or an existing one. For
an existing guide, run start.py first. When it says `NOTHING CHANGED`, run it again with `--again`: it
gives you the draft of the guide as it is.

Read the draft before the code: What matters, impact, risks, comments and What is missing say where to look.
Then confirm every suggestion in the code. The guide is context, not proof.

- A suggestion is a concrete change, test or follow-up that ties to an item, a comment or a gap.
- Prefer defects, missing tests on a flagged path, broken contracts, unsafe defaults and a function that mixes the concerns of two flows. No nits.
- Do not repeat a risk, unless you say what to change.
- 0 to 12. When there is none: `<section id="suggestions"><p>No suggestions. Checked against the guide and the change.</p></section>`

```
<article data-risk="high" data-kind="Bug" data-how="seen" data-at="src/a.ts:44">
  <h4>The lock has no limit</h4>
  <ul><li><b>Issue:</b> …</li><li><b>Suggestion:</b> …</li><li><b>Context:</b> …</li></ul>
  <pre data-at="src/a.ts:40-46"></pre>
</article>
```

`data-kind`: Bug, Gap, Test, Security, Contract or Suggestion. Never post them.
