# Step 5 diagram types

| Visual              | Mermaid type                            | Shows                                                                                                                           |
| ------------------- | --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| Journey             | `sequenceDiagram` (or `journey`)        | One representative request/user flow across actors and services, end to end                                                     |
| Architecture        | `flowchart` with `subgraph` per layer   | Components touched and how they connect; changed vs. added vs. unchanged                                                        |
| DB and domain model | `erDiagram` / `classDiagram`            | New or changed tables, columns, relations, entities, value objects; migration                                                   |
| Modules involved    | `flowchart` of packages/directories     | Which modules changed and the dependencies between them                                                                         |
| Change impact       | `flowchart TB` in layers                | Layered dependency graph, see [layers.md](layers.md). Node color by risk, changed nodes outlined                                |
| Temporal coupling   | `sequenceDiagram`                       | Timeline under the impact graph: Request A and Request B lanes, race window in a `rect`. Never draw temporal edges on the graph |
| API endpoints       | HTML table (method, path, change, auth) | New/changed/removed endpoints, request and response shape changes, breaking?                                                    |
