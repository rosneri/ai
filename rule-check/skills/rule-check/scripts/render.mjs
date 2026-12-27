// Puts run.json into the fixed template and writes one HTML file. The same run.json gives the same page.
//   node render.mjs <run.json> [<page.html>]
// The data goes into the page as JSON. The template shows it with text nodes only, so no value becomes markup.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const template = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "template.html");
const FORMAT = 1;
const VERDICTS = ["held", "held in a sample", "broken", "empty", "weak", "unrun"];

export function validate(run) {
  const missing = [];
  const need = (value, name) => {
    if (
      value === undefined ||
      value === null ||
      value === "" ||
      (Array.isArray(value) && value.length === 0)
    )
      missing.push(name);
  };
  if (run.format !== FORMAT)
    throw new Error(`run.json has format ${run.format}. This renderer reads format ${FORMAT}.`);
  for (const key of ["name", "title", "startedAt", "command"]) need(run[key], key);
  need(run.result?.sentence, "result.sentence");
  need(run.result?.verdict, "result.verdict");
  need(run.environment?.name, "environment.name");
  need(run.targets, "targets");
  for (const key of ["parts", "rule", "story", "decision"])
    need(run.simple?.[key], `simple.${key}`);
  for (const key of ["notTried", "assumptions", "dataAge", "notRead"])
    need(run.limits?.[key], `limits.${key}`);
  need(run.rules, "rules");
  (run.rules ?? []).forEach((rule, i) => {
    for (const key of ["id", "sentence", "source", "method", "verdict"])
      need(rule[key], `rules[${i}].${key}`);
    if (!VERDICTS.includes(rule.verdict))
      missing.push(`rules[${i}].verdict (one of ${VERDICTS.join(", ")})`);
    for (const key of ["tried", "applied", "broke", "total"])
      if (typeof rule[key] !== "number") missing.push(`rules[${i}].${key}`);
    if (rule.verdict === "unrun") need(rule.reason, `rules[${i}].reason`);
    (rule.findings ?? []).forEach((finding, k) => {
      for (const key of ["title", "smallest", "expected", "did", "affects"])
        need(finding[key], `rules[${i}].findings[${k}].${key}`);
    });
  });
  const words = JSON.stringify([run.title, run.result, run.simple]);
  if (/\b(proved|proven|safe)\b/i.test(words))
    missing.push(
      'words: the title, the result and the simple view must not say "proved" or "safe"',
    );
  if (missing.length) throw new Error(`run.json is not complete:\n- ${missing.join("\n- ")}`);
}

export function render(runFile, pageFile = path.join(path.dirname(runFile), "index.html")) {
  const run = JSON.parse(fs.readFileSync(runFile, "utf8"));
  validate(run);
  const escape = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
  const json = JSON.stringify(run).replace(
    /[<>&\u2028\u2029]/g,
    (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"),
  );
  const page = fs
    .readFileSync(template, "utf8")
    .replace("{{TITLE}}", () => escape(run.title))
    .replace("{{RUN_JSON}}", () => json);
  fs.writeFileSync(pageFile, page);
  return pageFile;
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  console.log(
    render(path.resolve(process.argv[2]), process.argv[3] && path.resolve(process.argv[3])),
  );
}
