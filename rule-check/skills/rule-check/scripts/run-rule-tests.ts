// Runs the rule tests of a project and writes a short summary. Copy this file into the project.
//   bun run-rule-tests.ts [part of a path ...] [--runner bun|vitest]
// Start it in the root of the project. It exits with 1 when a rule is broken or a test did not
// run, and with 2 when there is nothing to run.
import { spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import type { RuleResult, State } from "./rule-test";

type Runner = "bun" | "vitest";

interface Group {
  folder: string;
  runner: Runner;
  files: string[];
}

interface Outcome {
  rules: RuleResult[];
  problems: string[];
}

const TEST_FILE = /\.rules\.test\.[cm]?[jt]sx?$/;
const SKIPPED_FOLDERS = new Set(["node_modules", "dist"]);
const AT_ONCE = 4;
const TIME_LIMIT_MS = 10 * 60_000;

const root = fs.realpathSync(process.cwd());
const out = path.join(root, ".rule-tests");
const short = (file: string) => path.relative(root, file) || ".";

function stop(message: string): never {
  console.error(message);
  process.exit(2);
}

function readArguments(): { names: string[]; forced: Runner | undefined } {
  const names = process.argv.slice(2).filter((arg) => arg !== "--");
  const at = names.indexOf("--runner");
  if (at < 0) return { names, forced: undefined };
  const [, forced] = names.splice(at, 2);
  if (forced !== "bun" && forced !== "vitest") stop("After --runner, write bun or vitest.");
  return { names, forced };
}

/** Folders that start with a dot are not read, because they can hold other copies of the code. */
function testFiles(folder: string): string[] {
  return fs.readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(folder, entry.name);
    if (entry.isDirectory())
      return SKIPPED_FOLDERS.has(entry.name) || entry.name.startsWith(".") ? [] : testFiles(full);
    return TEST_FILE.test(entry.name) ? [full] : [];
  });
}

/** The folder and each folder above it, up to the root of the project. */
function foldersUp(from: string): string[] {
  const above = path.dirname(from);
  return from === root || above === from ? [from] : [from, ...foldersUp(above)];
}

function namesVitest(folder: string): boolean {
  const { dependencies, devDependencies } = JSON.parse(
    fs.readFileSync(path.join(folder, "package.json"), "utf8"),
  );
  return "vitest" in { ...dependencies, ...devDependencies };
}

/** The nearest package that names Vitest runs the file with it. Without one, `bun test` does. */
function placeOf(file: string, forced: Runner | undefined): Omit<Group, "files"> {
  const packages = foldersUp(path.dirname(file)).filter((folder) =>
    fs.existsSync(path.join(folder, "package.json")),
  );
  const withVitest = forced === "bun" ? undefined : packages.find(namesVitest);
  if (withVitest) return { folder: withVitest, runner: "vitest" };
  return { folder: packages[0] ?? root, runner: forced ?? "bun" };
}

function groupsOf(files: string[], forced: Runner | undefined): Group[] {
  const groups = new Map<string, Group>();
  for (const file of files) {
    const place = placeOf(file, forced);
    const key = `${place.runner} ${place.folder}`;
    const group = groups.get(key) ?? { ...place, files: [] };
    group.files.push(file);
    groups.set(key, group);
  }
  return [...groups.values()];
}

function commandOf({ folder, runner, files }: Group, report: string): string[] {
  if (runner === "bun")
    return ["test", "--reporter=junit", `--reporter-outfile=${report}`, ...files];
  const vitest = foldersUp(folder)
    .map((above) => path.join(above, "node_modules/vitest/vitest.mjs"))
    .find((file) => fs.existsSync(file));
  if (!vitest) throw new Error("Vitest is not installed.");
  // `bin/vitest` can be a shell script, so Bun gets the JavaScript file.
  return [
    "--bun",
    vitest,
    "run",
    "--reporter=default",
    "--reporter=junit",
    `--outputFile.junit=${report}`,
    "--coverage.enabled=false",
    ...files,
  ];
}

function run(args: string[], cwd: string, results: string) {
  return new Promise<{ code: number | null; output: string }>((resolve) => {
    let output = "";
    const child = spawn(process.execPath, args, {
      cwd,
      env: { ...process.env, RULE_TEST_RESULTS: results },
      stdio: ["ignore", "pipe", "pipe"],
      timeout: TIME_LIMIT_MS,
    });
    child.stdout.on("data", (part) => (output += part));
    child.stderr.on("data", (part) => (output += part));
    child.once("error", (error) => resolve({ code: null, output: String(error) }));
    child.once("close", (code) => resolve({ code, output }));
  });
}

async function outcomeOf(group: Group, results: string): Promise<Outcome> {
  const where = `${short(group.folder)} (${group.runner})`;
  fs.mkdirSync(results, { recursive: true });
  const report = path.join(results, "junit.xml");
  try {
    const { code, output } = await run(commandOf(group, report), group.folder, results);
    const rules = fs
      .readdirSync(results)
      .filter((name) => name.endsWith(".json"))
      .map((name): RuleResult => JSON.parse(fs.readFileSync(path.join(results, name), "utf8")));
    const xml = fs.existsSync(report) ? fs.readFileSync(report, "utf8") : "";
    const failed = Number(/<testsuites [^>]*?failures="(\d+)"/.exec(xml)?.[1] ?? 0);
    const skipped = xml.split("<skipped").length - 1;
    const failedRules = rules.filter(({ state }) => state === "broken" || state === "repair");
    const ran = new Set(rules.map(({ file }) => file && fs.realpathSync(file)));

    const problems = group.files
      .filter((file) => !ran.has(file))
      .map((file) => `${short(file)}: no rule gave a result.`);
    if (skipped > 0) problems.push(`${where}: ${skipped} tests were skipped.`);
    if (failed > failedRules.length)
      problems.push(`${where}: ${failed - failedRules.length} failures without a rule result.`);
    if (code !== 0 && failed === 0 && problems.length === 0)
      problems.push(`${where}: the test run stopped with code ${code}.`);
    if (problems.length > 0) problems.push(`${where} said:\n${output.trim().slice(-3000)}`);
    return {
      rules: rules.map((rule) => ({ ...rule, file: rule.file && short(rule.file) })),
      problems,
    };
  } catch (error) {
    return { rules: [], problems: [`${where}: ${String(error)}`] };
  }
}

const n = (value: number) => value.toLocaleString("en-US");
const sum = (rules: RuleResult[], key: "applied" | "faults") =>
  rules.reduce((total, rule) => total + rule[key], 0);

function linesOf(rule: RuleResult): string[] {
  const head = `- **${rule.state}**: ${rule.says}`;
  const counts = `${n(rule.applied)} of ${n(rule.cases)} cases, ${rule.faults} planted faults`;
  return [
    `${head} (${counts}; source: ${rule.source}; \`${rule.file ?? "unknown file"}\`)`,
    ...(rule.open === null ? [] : [`  - Question: ${rule.open}`]),
    ...(rule.broke > 0
      ? [`  - ${n(rule.broke)} cases break it, such as: ${rule.examples.join(" | ")}`]
      : []),
    ...rule.why.map((why) => `  - ${why}`),
  ];
}

function summaryOf({ rules, problems }: Outcome, names: string[], files: number): string {
  const order: State[] = ["broken", "repair", "open", "holds"];
  const count = (state: State) => rules.filter((rule) => rule.state === state).length;
  return [
    "# Rule tests",
    "",
    `${names.length > 0 ? `Only: ${names.join(", ")}. ` : ""}${rules.length} rules in ${files} files: ` +
      `${count("holds")} hold, ${count("broken")} broken, ${count("open")} open, ${count("repair")} to repair.`,
    `The rules applied to ${n(sum(rules, "applied"))} cases. ${n(sum(rules, "faults"))} planted faults.`,
    "",
    ...order.flatMap((state) => rules.filter((rule) => rule.state === state).flatMap(linesOf)),
    ...(problems.length > 0 ? ["", "## Did not run", "", ...problems.map((p) => `- ${p}`)] : []),
    "",
  ].join("\n");
}

if (!process.versions.bun) stop("Run this file with Bun: bun run-rule-tests.ts");
const { names, forced } = readArguments();
const all = testFiles(root).sort();
const unknown = names.filter((name) => !all.some((file) => short(file).includes(name)));
if (unknown.length > 0) stop(`No rule test has this in its path: ${unknown.join(", ")}`);
const files = all.filter(
  (file) => names.length === 0 || names.some((name) => short(file).includes(name)),
);
if (files.length === 0) stop("No *.rules.test.* file found.");

fs.rmSync(out, { recursive: true, force: true });
fs.mkdirSync(out);
// The folder ignores itself, so the project's .gitignore stays as it is.
fs.writeFileSync(path.join(out, ".gitignore"), "*\n");

const waiting = [...groupsOf(files, forced).entries()];
const outcomes: Outcome[] = [];
async function work(): Promise<void> {
  for (let next = waiting.shift(); next; next = waiting.shift())
    outcomes.push(await outcomeOf(next[1], path.join(out, "raw", String(next[0]))));
}
await Promise.all(Array.from({ length: AT_ONCE }, work));

const outcome: Outcome = {
  rules: outcomes
    .flatMap(({ rules }) => rules)
    .sort((a, b) => `${a.file} ${a.says}`.localeCompare(`${b.file} ${b.says}`)),
  problems: outcomes.flatMap(({ problems }) => problems),
};
const summary = summaryOf(outcome, names, files.length);
fs.rmSync(path.join(out, "raw"), { recursive: true, force: true });
fs.writeFileSync(path.join(out, "summary.md"), summary);
fs.writeFileSync(path.join(out, "results.json"), `${JSON.stringify(outcome, null, 2)}\n`);
console.log(summary);
console.log("Saved: .rule-tests/summary.md and .rule-tests/results.json");
const bad = outcome.rules.some(({ state }) => state === "broken" || state === "repair");
process.exit(bad || outcome.problems.length > 0 ? 1 : 0);
