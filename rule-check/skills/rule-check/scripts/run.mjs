// Runs one check folder from start to end and writes run.json and the page.
//   node run.mjs <check folder> [--out <folder>] [--open]
// `bun --no-install run.mjs` does the same.
// The folder has check.json (what to check), one or more *.ts files (the calls to the real code)
// and notes.json (the words that a person or Claude wrote about the results).
// Repos are read with `git archive` only. Nothing is written in them.

import { execFileSync, spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "./bundle.mjs";
import { render } from "./render.mjs";
import { runScreens } from "./screens.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const checkDir = path.resolve(args[0] ?? ".");
const option = (name) => (args.includes(name) ? args[args.indexOf(name) + 1] : null);
const config = JSON.parse(fs.readFileSync(path.join(checkDir, "check.json"), "utf8"));
const notes = JSON.parse(fs.readFileSync(path.join(checkDir, "notes.json"), "utf8"));
const today = new Date().toLocaleDateString("en-CA");
const outDir = path.resolve(
  option("--out") ?? path.join(os.homedir(), "rule-checks", `${today}-${config.name}`),
);
const reposRoot = process.env.RULE_CHECK_REPOS ?? path.join(os.homedir(), "Developer");
const startedAt = new Date();
const work = fs.mkdtempSync(path.join(os.tmpdir(), "rule-check-"));
fs.mkdirSync(outDir, { recursive: true });

const git = (repo, ...rest) =>
  execFileSync("git", ["-C", path.resolve(reposRoot, repo), ...rest], { maxBuffer: 1 << 28 });
const stop = (message) => {
  throw new Error(message);
};

/** Ids can differ between environments, so data of two environments gives false results. */
function environmentOf(files) {
  const names = new Set(
    files.map((file) => /(^|\/)env\/([^/]+)\//.exec(file)?.[2]).filter(Boolean),
  );
  if (names.size > 1)
    stop(
      `Refused: the data files come from ${names.size} environments (${[...names].join(", ")}). Use one environment.`,
    );
  return [...names][0] ?? null;
}

const targets = {};
const dataFiles = [];
const standIns = new Set();

function copyTargets() {
  for (const t of config.targets) {
    const dir = path.join(work, "code", t.id);
    fs.mkdirSync(dir, { recursive: true });
    const tar = git(t.repo, "archive", t.commit, "--", ...t.paths);
    execFileSync("tar", ["-x", "-C", dir], { input: tar });
    const [sha, date] = git(t.repo, "log", "-1", "--format=%H %cs", t.commit)
      .toString()
      .trim()
      .split(" ");
    targets[t.id] = { ...t, dir, sha, commitDate: date };
  }
}

/** Data files are copied out of the repo at a fixed commit, then turned into rules.json. */
function copyData(data) {
  const dir = path.join(work, "data", data.id);
  fs.mkdirSync(dir, { recursive: true });
  const environment = environmentOf(data.files);
  if (environment && config.environment.name !== environment)
    stop(
      `Refused: the data is from ${environment}, but the check says ${config.environment.name}.`,
    );
  const local = data.files.map((file, i) => {
    const content = git(data.repo, "show", `${data.commit}:${file}`);
    const to = path.join(dir, `${String(i).padStart(3, "0")}-${path.basename(file)}`);
    fs.writeFileSync(to, content);
    if (!dataFiles.some((d) => d.repo === data.repo && d.commit === data.commit && d.path === file))
      dataFiles.push({
        repo: data.repo,
        commit: data.commit,
        path: file,
        sha256: createHash("sha256").update(content).digest("hex").slice(0, 16),
      });
    return to;
  });
  if (data.convert === "sql")
    execFileSync("python3", [
      path.join(here, "sql2json.py"),
      path.join(dir, "rules.json"),
      ...local,
    ]);
  return dir;
}

/** Changes one place in a copy. The text must be there exactly once. */
function plant(file, from, to) {
  const before = fs.readFileSync(file, "utf8");
  const parts = before.split(from);
  if (parts.length !== 2)
    stop(
      `The text of the planted change is in ${parts.length - 1} places of ${path.basename(file)}, not in 1.`,
    );
  fs.writeFileSync(file, parts.join(to));
  return () => fs.writeFileSync(file, before);
}

function refuseStandIns(used) {
  const forbidden = used.filter((name) => !(config.permittedStandIns ?? []).includes(name));
  if (forbidden.length)
    stop(
      `The checked logic used a stand-in that is not permitted: ${forbidden.join(", ")}. Add the real package or permit the stand-in.`,
    );
}

/** `nodeModules` of the repo, for the real packages. A monorepo can name other folders. */
const modulesOf = (targetId) =>
  (config.realPackages ?? []).length
    ? (config.nodeModules ?? ["node_modules"]).map((dir) =>
        path.resolve(reposRoot, targets[targetId].repo, dir),
      )
    : [];

async function execute(rule, targetId, dataDir, label, csvFile, shotsDir) {
  const entry = path.join(work, `${label}.entry${path.extname(rule.entry)}`);
  const source = fs.readFileSync(path.join(checkDir, rule.entry), "utf8");
  fs.writeFileSync(entry, source);
  // A rule with `look` is about a view: each case renders in a browser.
  if (rule.look) {
    const { result, standIns: found } = await runScreens({
      entry,
      work,
      label,
      codeDir: targets[targetId].dir,
      config,
      rule,
      nodeModules: modulesOf(targetId),
      csvFile,
      shotsDir,
    });
    found.forEach((name) => standIns.add(name));
    refuseStandIns(result.standInsUsed);
    return result;
  }
  const outfile = path.join(work, `${label}.cjs`);
  const found = await bundle({
    entry,
    outfile,
    aliases: { "@code": targets[targetId].dir, ...(dataDir && { "@data": dataDir }) },
    realPackages: config.realPackages ?? [],
    nodeModules: modulesOf(targetId),
  });
  found.forEach((name) => standIns.add(name));
  const out = path.join(work, `${label}.json`);
  const command = [
    process.execPath,
    path.join(here, "cases.mjs"),
    outfile,
    out,
    csvFile ?? "",
    String(config.limit ?? ""),
    String(config.seed ?? ""),
  ];
  // On a Mac the check also runs with no network at all.
  const sandboxed = fs.existsSync("/usr/bin/sandbox-exec")
    ? ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)", ...command]
    : command;
  const child = spawnSync(sandboxed[0], sandboxed.slice(1), {
    encoding: "utf8",
    timeout: (config.timeoutSeconds ?? 600) * 1000,
  });
  if (!fs.existsSync(out))
    stop(
      `The check stopped early: ${child.error?.message ?? child.stderr?.slice(0, 600) ?? "no output"}`,
    );
  const result = JSON.parse(fs.readFileSync(out, "utf8"));
  if (result.error) stop(`The check stopped early: ${result.error}`);
  refuseStandIns(result.standInsUsed);
  return result;
}

const failing = (outcomes) => {
  const set = [];
  for (let i = 0; i < outcomes.length; i++) if (outcomes[i] === "2") set.push(i);
  return set;
};

function verdictOf(rule, result, faults) {
  if (result.applied === 0) return "empty";
  if (result.broke > 0) return "broken";
  const planted = faults.filter((f) => f.kind === "fault");
  if (planted.length < 2 || faults.some((f) => !f.ok) || !faults.some((f) => f.kind === "harmless"))
    return "weak";
  return result.sample ? "held in a sample" : "held";
}

function codeLinks(links) {
  return (links ?? []).map((link) => {
    const t = targets[link.target];
    const lines = fs.readFileSync(path.join(t.dir, link.file), "utf8").split("\n");
    const at = lines.findIndex((line) => line.includes(link.anchor));
    if (at < 0) stop(`No line with "${link.anchor}" in ${link.file}.`);
    const local = path.resolve(reposRoot, t.repo, link.file);
    return {
      repo: t.repo,
      commit: t.sha.slice(0, 8),
      file: link.file,
      line: at + 1,
      note: link.note,
      snippet: lines.slice(at, at + (link.lines ?? 6)).join("\n"),
      href: fs.existsSync(local)
        ? `${process.env.RULE_CHECK_EDITOR_URL ?? "vscode://file"}${encodeURI(local)}:${at + 1}`
        : null,
    };
  });
}

/** Fills {key} in a written sentence with the value of the smallest case, so the story and the case agree. */
const fill = (text, values) => text.replace(/\{(\w+)\}/g, (all, key) => values[key] ?? all);

async function checkRule(rule) {
  const base = { id: rule.id, sentence: rule.sentence, source: rule.source, method: rule.method };
  try {
    const dataDir = rule.data ? copyData(rule.data) : null;
    const versions = [];
    let main = null;
    for (const [i, version] of rule.versions.entries()) {
      const result = await execute(
        rule,
        version.target,
        dataDir,
        `${rule.id}-v${i}`,
        i === 0 ? path.join(outDir, `cases-${rule.id}.csv`) : null,
        i === 0 ? path.join(outDir, "shots", rule.id) : null,
      );
      versions.push({
        label: version.label,
        commit: targets[version.target].sha.slice(0, 8),
        tried: result.tried,
        applied: result.applied,
        broke: result.broke,
        same: main ? result.outcomes === main.outcomes : null,
      });
      main ??= result;
    }
    const faults = [];
    const baseline = new Set(failing(main.outcomes));
    for (const [i, fault] of (rule.faults ?? []).entries()) {
      const version = rule.versions[0];
      const file = fault.data
        ? path.join(dataDir, fault.file)
        : path.join(targets[version.target].dir, fault.file);
      const restore = plant(file, fault.from, fault.to);
      try {
        const result = await execute(rule, version.target, dataDir, `${rule.id}-f${i}`, null);
        const now = failing(result.outcomes);
        const fresh = now.filter((n) => !baseline.has(n)).length;
        const same = result.outcomes === main.outcomes;
        faults.push({
          name: fault.name,
          kind: fault.kind,
          where: fault.file,
          change: `${fault.from.trim()}  →  ${fault.to.trim()}`,
          broke: now.length,
          newFailures: fresh,
          ok: fault.kind === "fault" ? fresh > 0 : same,
        });
      } finally {
        restore();
      }
    }
    const said = notes.rules?.[rule.id] ?? {};
    const findings = main.findings.map((finding, i) => {
      const written = said.findings?.[finding.cause] ?? {};
      const values = Object.fromEntries(finding.smallest.map((e) => [e.key, e.value]));
      return {
        ...finding,
        id: `${rule.id}-F${i + 1}`,
        title: written.title ?? `Cause: ${finding.cause}`,
        unitsTitle: written.unitsTitle ?? null,
        story: (written.story ?? []).map((line) => fill(line, values)),
        affects: written.affects ?? { text: "Not known.", basis: "guess" },
        question: written.question ?? null,
        shows: written.shows ?? [`The rule broke in ${finding.count} cases.`],
        probableCause: written.probableCause ?? ["Not examined."],
        confirmed: written.confirmed ?? ["Nothing is confirmed."],
        code: codeLinks(written.code),
      };
    });
    const { findings: _f, standInsUsed, ...rest } = main;
    return {
      ...base,
      ...rest,
      findings,
      versions,
      faults,
      answersTitles: rule.answersTitles ?? null,
      // Above this size the page holds the grid counts only. The CSV file holds the cases.
      outcomes: main.total <= 200_000 ? main.outcomes : null,
      cells: gridCells(main),
      casesFile: `cases-${rule.id}.csv`,
      casesFileHas: main.total > 100_000 ? "failing cases only" : "all cases",
      verdict: verdictOf(rule, main, faults),
    };
  } catch (error) {
    return {
      ...base,
      verdict: "unrun",
      reason: String(error.message ?? error),
      total: 0,
      tried: 0,
      applied: 0,
      broke: 0,
      findings: [],
      faults: [],
      versions: [],
    };
  }
}

/** For each cell of the grid: cases tried, rule applied, rule broke, and the failing case with the most plain values. */
function gridCells(result) {
  if (!result.grid) return null;
  const { dimensions: dims, outcomes, grid } = result;
  const cells = dims[grid.rows].values.map(() =>
    dims[grid.cols].values.map(() => ({
      tried: 0,
      applied: 0,
      broke: 0,
      example: null,
      score: Infinity,
    })),
  );
  const sizes = dims.map((d) => d.values.length);
  const at = Array.from({ length: dims.length }).fill(0);
  for (let n = 0; n < outcomes.length; n++) {
    const o = outcomes[n];
    if (o !== "-") {
      const cell = cells[at[grid.rows]][at[grid.cols]];
      cell.tried++;
      if (o !== "0") cell.applied++;
      if (o === "2") {
        cell.broke++;
        const score = at.reduce((s, v, i) => s + (v === dims[i].plain ? 0 : 1), 0);
        if (score < cell.score) {
          cell.score = score;
          cell.example = at.map((v, i) => dims[i].values[v].label);
        }
      }
    }
    for (let i = dims.length - 1; i >= 0; i--) {
      if (++at[i] < sizes[i]) break;
      at[i] = 0;
    }
  }
  return cells.map((row) => row.map(({ score, ...cell }) => cell));
}

try {
  copyTargets();
  const rules = [];
  for (const rule of config.rules) rules.push(await checkRule(rule));
  const broken = rules.filter((r) => r.verdict === "broken").length;
  const worst = ["broken", "unrun", "weak", "empty", "held in a sample", "held"].find((v) =>
    rules.some((r) => r.verdict === v),
  );
  const sentence = (r) =>
    ({
      broken: `The rule broke in ${n(r.broke)} of the ${n(r.applied)} cases where it applied.`,
      held: `No case broke this rule in the ${n(r.tried)} cases that we tried.`,
      "held in a sample": `No case broke this rule in a sample of ${n(r.tried)} of ${n(r.total)} cases.`,
      empty: `The rule never applied in the ${n(r.tried)} cases that we tried, so the check says nothing.`,
      weak: `The check missed a planted change, or has too few of them. Its result does not count.`,
      unrun: `The check did not run. ${r.reason}`,
    })[r.verdict];
  const n = (value) => value.toLocaleString("en-US");
  const run = {
    format: 1,
    name: config.name,
    title: config.title,
    startedAt: startedAt.toISOString(),
    durationSeconds: Math.round((Date.now() - startedAt) / 100) / 10,
    result: {
      verdict: worst,
      rulesChecked: rules.length,
      rulesBroken: broken,
      sentence:
        rules.length === 1 ? sentence(rules[0]) : `${broken} of ${rules.length} rules broke.`,
      perRule: Object.fromEntries(rules.map((r) => [r.id, sentence(r)])),
    },
    environment: config.environment,
    targets: Object.values(targets).map((t) => ({
      id: t.id,
      repo: t.repo,
      commit: t.sha,
      commitDate: t.commitDate,
      paths: t.paths,
    })),
    dataFiles,
    standIns: [...standIns]
      .sort()
      .map((name) => ({ name, permittedUse: (config.permittedStandIns ?? []).includes(name) })),
    realPackages: config.realPackages ?? [],
    command: `${process.versions.bun ? "bun --no-install" : "node"} ${path.join(here, "run.mjs").replace(os.homedir(), "~")} ${checkDir.replace(os.homedir(), "~")}`,
    simple: notes.simple,
    rules,
    limits: notes.limits,
  };
  const runFile = path.join(outDir, "run.json");
  fs.writeFileSync(runFile, JSON.stringify(run, null, 1) + "\n");
  const page = path.join(outDir, "index.html");
  render(runFile, page);
  console.log(run.result.sentence);
  for (const r of rules)
    console.log(
      `${r.id}: ${r.verdict} | tried ${r.tried} | applied ${r.applied} | broke ${r.broke} | planted: ${r.faults.map((f) => `${f.kind} ${f.ok ? "ok" : "NOT OK"}`).join(", ") || "none"}${r.reason ? " | " + r.reason : ""}`,
    );
  console.log(page);
  if (args.includes("--open")) spawnSync("open", [page]);
} finally {
  fs.rmSync(work, { recursive: true, force: true });
}
