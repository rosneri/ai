# A small example

The repo `shop` has `src/price.ts`:

```ts
export const LIMIT = 10;
export function price(n: number): number {
  return n > LIMIT ? n - 1 : n;
}
```

`check.json`:

```json
{
  "name": "price",
  "title": "Can a price be negative?",
  "environment": { "name": "code only" },
  "targets": [{ "id": "t", "repo": "shop", "commit": "HEAD", "paths": ["src"] }],
  "rules": [
    {
      "id": "R1",
      "entry": "check.ts",
      "sentence": "A price is not negative.",
      "source": "My guess",
      "method": "Always true",
      "versions": [{ "label": "HEAD", "target": "t" }],
      "faults": [
        {
          "kind": "fault",
          "name": "Below zero",
          "file": "src/price.ts",
          "from": "n - 1 : n",
          "to": "n - 1 : n - 100"
        },
        {
          "kind": "fault",
          "name": "Large price",
          "file": "src/price.ts",
          "from": "? n - 1",
          "to": "? -n"
        },
        {
          "kind": "harmless",
          "name": "Same test",
          "file": "src/price.ts",
          "from": "n > LIMIT",
          "to": "LIMIT < n"
        }
      ]
    }
  ]
}
```

`check.ts`:

```ts
import { price } from "@code/src/price";

export const dimensions = [
  {
    key: "n",
    label: "Number of items",
    plain: 0,
    values: [0, 9, 10, 11].map((n) => ({
      value: n,
      label: String(n),
      why: "Around the limit of 10",
    })),
  },
];

export function run(v: any) {
  const p = price(v.n);
  return {
    applies: true,
    holds: p >= 0,
    expected: "The price is not negative.",
    did: `Price ${p}`,
    cause: "negative",
  };
}
```

`notes.json`:

```json
{
  "simple": {
    "parts": [{ "name": "Price", "text": "What the buyer pays." }],
    "rule": ["A price is not negative."],
    "story": [{ "label": "Number of items", "value": "9" }],
    "decision": ["Nothing to decide."]
  },
  "limits": {
    "notTried": ["Other numbers."],
    "assumptions": ["Made-up code."],
    "dataAge": ["No data."],
    "notRead": ["Nothing else."]
  }
}
```

Then run `node <skill>/scripts/run.mjs <check folder> --open`, or the same with `bun --no-install`.

The same rule as a regular test is in [tests.md](tests.md).
