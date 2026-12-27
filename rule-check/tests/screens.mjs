// Shows that the view checks work: a made-up component with two real defects, planted faults,
// a harmless change and a rule that holds. Needs esbuild and playwright with Chromium.
//   node tests/screens.mjs [pages folder]

import { execFileSync } from "node:child_process";
import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const skill = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "skills", "rule-check");
const work = fs.mkdtempSync(path.join(os.tmpdir(), "rule-check-screens-"));
const out = path.resolve(process.argv[2] ?? path.join(work, "pages"));
const write = (file, text) => {
  fs.mkdirSync(path.dirname(path.join(work, file)), { recursive: true });
  fs.writeFileSync(path.join(work, file), text);
};

write(
  "repos/demo/src/card.css",
  `.card { border: 1px solid #888; padding: 8px; max-width: 100%; box-sizing: border-box; }
.title { width: 180px; white-space: nowrap; overflow: hidden; }
.go { min-width: 44px; min-height: 32px; background: #1d4ed8; color: #fff; border: 0; }
.dark .card { background: #111; color: #eee; }
`,
);
write(
  "repos/demo/src/card.ts",
  `import "./card.css";
export function card(root: HTMLElement, title: string, button: string) {
  const box = document.createElement("div");
  box.className = "card";
  const head = document.createElement("div");
  head.className = "title";
  head.textContent = title;
  const go = document.createElement("button");
  go.className = "go";
  go.textContent = button;
  box.append(head, go);
  root.append(box);
}
`,
);
const git = (...args) => execFileSync("git", ["-C", path.join(work, "repos/demo"), ...args]);
git("init", "-q");
git("add", ".");
git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x");

write(
  "check/check.ts",
  `import { card } from "@code/src/card";
const list = (values: any[], why: string) => values.map((value) => ({ value, label: String(value || "empty"), why }));
export const dimensions = [
  { key: "title", label: "Title", values: list(["Order", "A very long title for an order of many things", ""], "Short, long, empty") },
  { key: "button", label: "Button text", values: list(["Open", ""], "With and without text") },
  { key: "width", label: "Width", plain: 1, values: list([320, 800], "Phone and desktop") },
  { key: "theme", label: "Theme", values: list(["light", "dark"], "Both themes") },
];
export const mount = (v: any, root: HTMLElement) => card(root, v.title, v.button);
`,
);
const rule = (id, look, sentence, faults) => ({
  id,
  entry: "check.ts",
  look,
  sentence,
  source: "My guess",
  method: "On every view",
  versions: [{ label: "HEAD", target: "t" }],
  faults,
});
const fault = (name, file, from, to, kind = "fault") => ({ kind, name, file, from, to });
const harmless = fault(
  "Same colour, other form",
  "src/card.css",
  "#1d4ed8",
  "rgb(29 78 216)",
  "harmless",
);
write(
  "check/check.json",
  JSON.stringify({
    name: "card",
    title: "Does the card look right with each option?",
    environment: { name: "code only" },
    targets: [{ id: "t", repo: "demo", commit: "HEAD", paths: ["src"] }],
    rules: [
      rule("R1", "clipped", "No text of the card is cut off.", []),
      rule("R2", "names", "Each control has a name.", []),
      rule("R3", "contrast", "Text has enough contrast.", [
        fault("Grey button text", "src/card.css", "color: #fff;", "color: #4b6fd0;"),
        fault("Grey card text", "src/card.css", "color: #eee;", "color: #333;"),
        harmless,
      ]),
      rule("R4", "overflow", "Nothing goes past the sides.", [
        fault("Wide card", "src/card.css", "max-width: 100%;", "width: 500px;"),
        fault("Wide title", "src/card.css", "width: 180px;", "width: 900px;"),
        harmless,
      ]),
    ],
  }),
);
write(
  "check/notes.json",
  JSON.stringify({
    simple: {
      parts: [{ name: "Card", text: "A title and a button." }],
      rule: ["The card looks right with each option."],
      story: [{ label: "Title", value: "A long title" }],
      decision: ["Decide what a long title does."],
    },
    limits: {
      notTried: ["Other browsers than Chromium."],
      assumptions: ["Made-up component."],
      dataAge: ["No data."],
      notRead: ["Nothing else."],
    },
  }),
);

execFileSync(
  process.execPath,
  [path.join(skill, "scripts/run.mjs"), path.join(work, "check"), "--out", out],
  {
    env: { ...process.env, RULE_CHECK_REPOS: path.join(work, "repos") },
    stdio: "inherit",
  },
);
const run = JSON.parse(fs.readFileSync(path.join(out, "run.json"), "utf8"));
const [clipped, names, contrast, overflow] = run.rules;
assert.equal(clipped.verdict, "broken");
assert.equal(clipped.broke, 8); // the long title, in each of 2 buttons, widths and themes
assert.equal(names.verdict, "broken");
assert.equal(names.broke, 12); // the empty button text
assert.equal(contrast.verdict, "held", JSON.stringify(contrast));
assert.equal(overflow.verdict, "held", JSON.stringify(overflow));
assert.equal(clipped.findings[0].visual.shots.length, 2);
assert.equal(clipped.gallery.length, 24);
assert.ok(fs.existsSync(path.join(out, clipped.gallery[0].src)));
console.log("ok  view checks: broken, held, planted faults, harmless change, pictures");
console.log(`page: ${path.join(out, "index.html")}`);
