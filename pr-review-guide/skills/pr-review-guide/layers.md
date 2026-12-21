# Change impact graph: layers

Draw "Change impact and risk" as a layered dependency graph. Use `flowchart TB`. One `subgraph` per
band, from top to bottom:

1. **Triggers**: HTTP routes, webhooks, jobs, events that start the flow.
2. **Affected callers**: code that calls the changed code.
3. **Changed in this PR**: the changed nodes. Outline them (`classDef changed stroke-width:3px`).
4. **Direct callees**: code the changed code calls.
5. **Data and external**: tables, caches, queues, third-party APIs.

Rules:

- Edges follow the call direction: caller to changed to callee. Label them (`calls`, `reads`, `emits`).
- Direct links are solid (`-->`). Indirect links are dashed (`-.->`).
- Color nodes by risk with `classDef high/medium/low` (see Step 5). Light fills need `color:#1f2328`.
- Style each band: `style Callers fill:transparent,stroke:#888,stroke-dasharray:4 4`.
- Keep the band order with invisible links (`A ~~~ B`) when a band has no real edge to the next.
- Do not draw temporal edges here. Put them in the timeline under the graph (`sequenceDiagram`,
  Request A and Request B lanes, race window in a `rect`).
- Add one `.jump` line per node (see `links.md`) so each node gets the Open file and Review buttons.
- Fewer than 15 nodes. Skip an empty band.

Skeleton:

```
flowchart TB
  subgraph Triggers
    T1[POST /transfer]
  end
  subgraph Callers[Affected callers]
    C1[TransferService]
  end
  subgraph Changed[Changed in this PR]
    X1[CardRepository.reissue]:::high
  end
  subgraph Callees[Direct callees]
    D1[StripeClient]
  end
  subgraph Data[Data and external]
    S1[(cards)]
  end
  T1 --> C1 --> X1 --> D1
  X1 -.->|writes| S1
  classDef high fill:#ffc9c9,stroke:#cf222e,color:#1f2328
```
