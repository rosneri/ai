// Shows that a rule works as a normal test, in `bun test` and in Vitest on Bun, with made-up code.
// Needs Bun. It installs Vitest in a temporary folder.
//   bun tests/rule-tests.mjs
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const VITEST = "5.1.2";
const scripts = path.join(
  path.dirname(fileURLToPath(import.meta.url)),
  "../skills/rule-check/scripts",
);
// A space in the path is on purpose.
const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "rule tests-")));
const bun = process.versions.bun ? process.execPath : "bun";

const call = (cwd, ...args) => {
  const { status, stdout, stderr, error } = spawnSync(bun, args, { cwd, encoding: "utf8" });
  if (error) throw error;
  return { status, text: stdout + stderr };
};
const write = (file, text) => {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
};

const rule = (changes = {}) => {
  const parts = {
    says: '"A price is not negative"',
    source: '"my guess"',
    cases: "[0, 9, 10, 11]",
    breaks: "(price, n) => (price(n) < 0 ? `${n} items cost ${price(n)}` : undefined)",
    subject: "price",
    faults: '{ "always below zero": () => -1, "large is negative": (n) => (n > 10 ? -n : n) }',
    harmless: "(n) => (10 < n ? n - 1 : n)",
    ...changes,
  };
  const body = Object.entries(parts)
    .filter(([, value]) => value !== null)
    .map(([key, value]) => `  ${key}: ${value},\n`)
    .join("");
  return `checkRule<(n: number) => number, number>({\n${body}});\n`;
};
const HEAD = 'import { price } from "../src/price";\nimport { checkRule } from "./rule-test";\n';
const breaksNow = "(price, n) => (price(n) === 10 && n > 10 ? `${n} costs 10` : undefined)";
const breaksWithTen = "(price, n) => (n > 9 && price(n) === 10 ? `${n} costs 10` : undefined)";

// name: [the rule, the state, a text that the result has]
const cases = {
  holds: [rule(), "holds"],
  when: [rule({ applies: "(n) => n > 9" }), "holds"],
  promise: [rule({ breaks: "async (price, n) => (price(n) < 0 ? 'below' : undefined)" }), "holds"],
  broken: [
    rule({
      breaks: breaksNow,
      cases: "[9, 10, 11, 12]",
      faults: '{ "a": () => 10, "b": (n) => (n > 11 ? 10 : n) }',
    }),
    "broken",
    /11 costs 10/,
  ],
  open: [
    rule({
      open: '"Can 11 items cost as much as 10?"',
      breaks: breaksNow,
      cases: "[9, 10, 11, 12]",
      faults: '{ "a": () => 10, "b": (n) => (n > 11 ? 10 : n) }',
    }),
    "open",
    /11 costs 10/,
  ],
  settled: [rule({ open: '"Can a price be negative?"' }), "repair", /question is settled/],
  "none-applied": [rule({ applies: "(n) => n > 1000" }), "repair", /none of the 4 cases/],
  "no-cases": [rule({ cases: "[]" }), "repair", /none of the 0 cases/],
  "one-fault": [rule({ faults: '{ "always below zero": () => -1 }' }), "repair", /1 planted/],
  "missed-fault": [
    rule({ faults: '{ "always below zero": () => -1, "one more": (n) => n + 1 }' }),
    "repair",
    /missed the planted fault "one more"/,
  ],
  "old-break-is-no-find": [
    rule({
      open: '"Which price?"',
      breaks: breaksWithTen,
      cases: "[10, 12]",
      faults: '{ "all": () => 10, "the same": (n) => (n === 10 ? 10 : 0) }',
      harmless: "(n) => (10 < n ? n - 1 : n)",
    }),
    "repair",
    /missed the planted fault "the same"/,
  ],
  harmful: [rule({ harmless: "(n) => (n === 9 ? -1 : n)" }), "repair", /gave 1 cases a new/],
  "no-harmless": [rule({ harmless: null }), "repair", /no harmless change/],
  throws: [
    rule({
      breaks:
        "(price, n) => { if (n > 9) throw new Error('lost'); return price(n) < 0 ? 'x' : undefined; }",
    }),
    "repair",
    /stopped in the real code: Error: lost/,
  ],
  "wrong-answer": [rule({ breaks: "(price, n) => price(n) < 0" }), "repair", /a text or undefined/],
};

function project(name, manifest) {
  const dir = path.join(root, name);
  write(path.join(dir, "package.json"), JSON.stringify(manifest));
  write(
    path.join(dir, "src/price.ts"),
    "export const price = (n: number): number => (n > 10 ? n - 1 : n);\n",
  );
  for (const file of ["rule-test.ts", "run-rule-tests.ts"])
    write(path.join(dir, "rules", file), fs.readFileSync(path.join(scripts, file), "utf8"));
  return dir;
}

const runner = (dir, ...args) => {
  const { status, text } = call(dir, "rules/run-rule-tests.ts", ...args);
  const file = path.join(dir, ".rule-tests/results.json");
  const results = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, "utf8")) : null;
  return { status, text, results };
};

const withBun = project("with bun", { private: true });
const withVitest = project("with vitest", { private: true, devDependencies: { vitest: VITEST } });
const install = call(withVitest, "install");
assert.equal(install.status, 0, install.text);

for (const [name, dir] of [
  ["bun test", withBun],
  ["Vitest on Bun", withVitest],
]) {
  const testOf = (key) => path.join(dir, `rules/${key}.rules.test.ts`);
  for (const [key, [code]] of Object.entries(cases)) write(testOf(key), HEAD + code);

  const { status, text, results } = runner(dir);
  assert.equal(status, 1, text);
  assert.deepEqual(results.problems, [], text);
  assert.equal(results.rules.length, Object.keys(cases).length);
  for (const [key, [, state, says]] of Object.entries(cases)) {
    const found = results.rules.find((r) => r.file === `rules/${key}.rules.test.ts`);
    assert.equal(found?.state, state, `${key}: ${JSON.stringify(found)}`);
    if (says) assert.match([...found.why, ...found.examples].join("\n"), says, key);
  }
  assert.equal(fs.readFileSync(path.join(dir, ".rule-tests/.gitignore"), "utf8"), "*\n");
  console.log(`ok  ${name}: each state`);

  // The rule is also a normal test, without the runner script.
  for (const [key, [, state]] of Object.entries(cases)) {
    const own =
      dir === withBun
        ? call(dir, "test", testOf(key))
        : call(dir, "--bun", "node_modules/vitest/vitest.mjs", "run", testOf(key));
    const passes = state === "holds" || state === "open";
    assert.equal(own.status === 0, passes, `${key}: ${own.text}`);
  }
  console.log(`ok  ${name}: a normal test passes for "holds" and "open", and fails for the others`);

  const one = runner(dir, "holds", "open");
  assert.equal(one.status, 0, one.text);
  assert.deepEqual(one.results.rules.map((r) => r.state).sort(), ["holds", "open"]);
  assert.match(one.text, /Only: holds, open\. 2 rules in 2 files: 1 hold, 0 broken, 1 open/);
  assert.equal(runner(dir, "holds", "nothing-has-this").status, 2);
  console.log(`ok  ${name}: only the named files, and a wrong name stops the run`);

  const extra = {
    "does-not-load": [`${HEAD}${rule()}throw new Error("no start");\n`, /no start/],
    "is-skipped": [
      `import { test } from "vitest";\n${HEAD}${rule()}test.skip("later", () => {});\n`,
      /1 tests were skipped/,
    ],
    "other-test-fails": [
      `import { test } from "vitest";\n${HEAD}${rule()}test("other", () => { throw new Error("other"); });\n`,
      /1 failures without a rule result/,
    ],
    "has-no-rule": [
      'import { test } from "vitest";\ntest("nothing", () => {});\n',
      /has-no-rule.rules.test.ts: no rule gave a result/,
    ],
  };
  for (const [key, [code, says]] of Object.entries(extra)) {
    write(testOf(key), code);
    const { status: exit, results: got, text: said } = runner(dir, key);
    assert.equal(exit, 1, `${key}: ${said}`);
    assert.match(got.problems.join("\n"), says, key);
    fs.rmSync(testOf(key));
  }
  console.log(`ok  ${name}: a file that did not run is not silent`);
}

// One repo with two packages: each package gets its own runner.
const both = path.join(root, "both");
write(path.join(both, "package.json"), '{ "private": true }');
fs.cpSync(withBun, path.join(both, "packages/a"), { recursive: true });
fs.cpSync(withVitest, path.join(both, "packages/b"), { recursive: true, verbatimSymlinks: true });
fs.cpSync(path.join(withBun, "rules/run-rule-tests.ts"), path.join(both, "run-rule-tests.ts"));
fs.cpSync(path.join(withBun, "rules/rule-test.ts"), path.join(both, "rule-test.ts"));
const mixed = call(both, "run-rule-tests.ts", "holds.rules");
assert.equal(mixed.status, 0, mixed.text);
assert.match(mixed.text, /packages\/a\/rules\/holds/);
assert.match(mixed.text, /packages\/b\/rules\/holds/);
fs.rmSync(path.join(both, "packages/b/node_modules"), { recursive: true });
const missing = call(both, "run-rule-tests.ts", "holds.rules");
assert.equal(missing.status, 1, missing.text);
assert.match(missing.text, /packages\/b \(vitest\): Error: Vitest is not installed/);
const forced = call(both, "run-rule-tests.ts", "holds.rules", "--runner", "bun");
assert.equal(forced.status, 0, forced.text);
console.log("ok  each package uses its own runner, and --runner changes it");

fs.rmSync(root, { recursive: true, force: true });
