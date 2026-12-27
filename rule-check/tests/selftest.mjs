// Shows that each verdict appears correctly on a page, and that mixed environments are refused.
// It makes a small repo of made-up code in a temporary folder. It reads no other repo.
//   node tests/selftest.mjs [folder for the pages]
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import assert from "node:assert/strict";
import { fileURLToPath } from "node:url";
import { render } from "../skills/rule-check/scripts/render.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = fs.mkdtempSync(path.join(os.tmpdir(), "rule-check-test-"));
const out = path.resolve(process.argv[2] ?? path.join(root, "pages"));
const write = (file, text) => {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
};

const repo = path.join(root, "repos/shop");
write(
  path.join(repo, "src/price.ts"),
  "export const LIMIT = 10;\nexport function price(n: number): number {\n  return n > LIMIT ? n - 1 : n;\n}\n",
);
write(
  path.join(repo, "src/remote.ts"),
  "import { send } from 'mail-service';\nexport const notify = () => send('x');\n",
);
write(path.join(repo, "data/env/staging/a.sql"), "INSERT INTO t (id) VALUES (1);\n");
write(path.join(repo, "data/env/production/b.sql"), "INSERT INTO t (id) VALUES (2);\n");
const git = (...args) =>
  execFileSync("git", ["-C", repo, ...args], {
    env: {
      ...process.env,
      GIT_AUTHOR_NAME: "t",
      GIT_AUTHOR_EMAIL: "t@t",
      GIT_COMMITTER_NAME: "t",
      GIT_COMMITTER_EMAIL: "t@t",
    },
  });
git("init", "-q");
git("add", ".");
git("commit", "-qm", "made-up code");

const check = (body) => `
import { price } from '@code/src/price';
export const dimensions = [{ key: 'n', label: 'Number of items', plain: 0, values: [0, 9, 10, 11].map((n) => ({ value: n, label: String(n), why: 'Around the limit of 10' })) }];
export function run(v: any) { ${body} }
`;
const answer = (applies, holds) =>
  `const p = price(v.n); return { applies: ${applies}, holds: ${holds}, expected: 'The price is not negative.', did: 'Price ' + p, cause: 'negative' };`;
const fault = (name, from, to, kind = "fault") => ({ name, kind, file: "src/price.ts", from, to });
const goodFaults = [
  fault("A price below zero", "n - 1 : n", "n - 1 : n - 100"),
  fault("A larger price becomes negative", "n > LIMIT ? n - 1", "n > LIMIT ? -n"),
  fault("Another way to write the same", "n > LIMIT", "LIMIT < n", "harmless"),
];

const cases = {
  held: { code: check(answer("true", "p >= 0")), faults: goodFaults },
  "held in a sample": {
    code: check(answer("true", "p >= 0")),
    faults: [goodFaults[0], fault("All negative", "n - 1 : n", "n - 1 : -1 - n"), goodFaults[2]],
    limit: 3,
  },
  empty: { code: check(answer("v.n > 1000", "p >= 0")), faults: goodFaults },
  weak: {
    code: check(answer("true", "p >= 0")),
    faults: [
      goodFaults[0],
      fault("A change that the rule cannot see", "n - 1 : n", "n - 2 : n"),
      goodFaults[2],
    ],
  },
  unrun: {
    code:
      "import { notify } from '@code/src/remote';\n" +
      check(`notify(); ${answer("true", "p >= 0")}`),
    faults: goodFaults,
    reason: /stand-in that is not permitted: mail-service/,
  },
  mixed: {
    code: check(answer("true", "p >= 0")),
    faults: goodFaults,
    verdict: "unrun",
    reason: /2 environments/,
    data: {
      id: "d",
      repo: "shop",
      commit: "HEAD",
      convert: "sql",
      files: ["data/env/staging/a.sql", "data/env/production/b.sql"],
    },
  },
};

for (const [name, c] of Object.entries(cases)) {
  const dir = path.join(root, "checks", name.replaceAll(" ", "-"));
  write(path.join(dir, "check.ts"), c.code);
  write(
    path.join(dir, "check.json"),
    JSON.stringify({
      name,
      title: `Self test: ${name}`,
      limit: c.limit,
      environment: { name: "code only" },
      targets: [{ id: "t", repo: "shop", commit: "HEAD", paths: ["src"] }],
      rules: [
        {
          id: "R1",
          entry: "check.ts",
          sentence: "A price is not negative.",
          source: "My guess",
          method: "Always true",
          data: c.data,
          versions: [{ label: "HEAD", target: "t" }],
          faults: c.faults,
        },
      ],
    }),
  );
  write(
    path.join(dir, "notes.json"),
    JSON.stringify({
      simple: {
        parts: [{ name: "Price", text: "Made up." }],
        rule: ["A price is not negative."],
        story: [{ label: "Items", value: "9" }],
        decision: ["None."],
      },
      limits: {
        notTried: ["Other numbers."],
        assumptions: ["Made-up code."],
        dataAge: ["No data."],
        notRead: ["Nothing else."],
      },
    }),
  );
  const pages = path.join(out, name.replaceAll(" ", "-"));
  execFileSync(
    process.execPath,
    [path.join(here, "../skills/rule-check/scripts/run.mjs"), dir, "--out", pages],
    { env: { ...process.env, RULE_CHECK_REPOS: path.join(root, "repos") } },
  );
  const run = JSON.parse(fs.readFileSync(path.join(pages, "run.json"), "utf8"));
  const want = c.verdict ?? name;
  assert.equal(run.rules[0].verdict, want, `${name}: ${run.rules[0].reason ?? ""}`);
  if (c.reason) assert.match(run.rules[0].reason, c.reason);
  assert.ok(
    fs.readFileSync(path.join(pages, "index.html"), "utf8").includes(`"verdict":"${want}"`),
  );
  console.log(`ok  ${name}: ${run.result.sentence}`);
}

// The renderer refuses a run with a missing field, and never lets a value become markup.
const file = path.join(out, "held/run.json");
const run = JSON.parse(fs.readFileSync(file, "utf8"));
write(
  path.join(root, "bad.json"),
  JSON.stringify({ ...run, limits: { ...run.limits, notRead: [] } }),
);
assert.throws(
  () => render(path.join(root, "bad.json"), path.join(root, "bad.html")),
  /limits\.notRead/,
);
write(
  path.join(root, "markup.json"),
  JSON.stringify({ ...run, title: "</script><img src=x onerror=alert(1)>" }),
);
assert.ok(
  !fs
    .readFileSync(render(path.join(root, "markup.json"), path.join(root, "markup.html")), "utf8")
    .includes("<img src=x"),
);
console.log("ok  a missing field stops the page, and text stays text");
console.log(`pages: ${out}`);
