# Per-item visuals for What matters

Pick the type that explains the item best:

- Architecture: `flowchart` of only the touched components, changed/added nodes colored
- Business logic: before/after rule as a decision `flowchart`, or `stateDiagram-v2` for states
- Decision: two-branch `flowchart`, chosen path vs. dashed alternative, cost on the rejected edge
- Critical path: mini `sequenceDiagram` end to end, `Note over` on the costly step
- Process: ordered `flowchart` of gates and rollout steps
- Risk: small blast-radius `flowchart` (trigger, affected, containment) with `classDef high/medium/low`

Keep each item visual compact: under ~8 nodes, short labels, one idea. It illustrates the item and
does not replace the full diagrams in Step 5. If Mermaid cannot express the point (a layout, a
before/after of values, a tiny table-like comparison), use the template's HTML/CSS **mini
diagram** (`.mini` boxes, arrows and a tag line, with `changed`/`added`/`removed` box classes). If a
visual would be invented (nothing verified to draw), draw only what you saw, mark the rest
`inferred` and dashed, and never leave the item without one. Add a one-line figcaption naming the
visual type.
