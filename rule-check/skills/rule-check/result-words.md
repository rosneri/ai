# Words for the result

Do not write "proved", "correct" or "safe" about a result. The strongest sentence is:

> No case broke this rule in the 1,000 cases that we tried.

| Verdict            | Meaning                                                                            |
| ------------------ | ---------------------------------------------------------------------------------- |
| `held`             | No case broke the rule, all combinations ran, and the planted faults were found    |
| `held in a sample` | The same, but not all combinations ran                                             |
| `broken`           | At least one case broke the rule                                                   |
| `empty`            | The rule never applied, so the check says nothing                                  |
| `weak`             | The check missed a planted fault, or has fewer than 2 faults and 1 harmless change |
| `unrun`            | The check did not run or stopped early, with the reason                            |

`run.mjs` writes the verdict and the sentence. Do not change them by hand.

For each finding, keep these apart:

- **The check shows:** only what the cases show.
- **Probable cause:** what you read in the code or data.
- **Confirmed:** what a person or a real record confirmed. Usually "Nothing is confirmed."

A check can find a gap or a conflict. It cannot say if a rule is the one that the business wants. A person decides that.
