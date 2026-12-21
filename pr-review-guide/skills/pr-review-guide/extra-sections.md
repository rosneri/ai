# Extra sections

After "Risks and open questions", the template has an `{{EXTRA_SECTIONS}}` slot. Use it only when a
visual or section makes this PR clearer. Use an empty string when nothing fits.

Good candidates:

- A state machine, when the PR adds or changes states or transitions (`stateDiagram-v2`).
- A data flow, when data moves through new steps or stores (`flowchart LR`).
- A rollout or migration order, when deploy order matters (`sequenceDiagram` or `gantt`).
- A config or flag matrix, when behavior depends on settings (HTML table).

Format, one block per section:

```
<details class="sec" id="extra-1" open>
  <summary>Title</summary>
  <ul class="pts"><li>Bullet.</li></ul>
  <pre class="mermaid">...</pre>
</details>
```

- Give each section a unique `id` (`extra-1`, `extra-2`). The sidebar entry is added automatically.
- Use bullets first and STE ([writing-style.md](writing-style.md)). No long paragraphs.
- Diagrams use the same `classDef` colors and `.jump` buttons as other diagrams.
- Add at most 3 extra sections. Do not repeat content from other sections.
