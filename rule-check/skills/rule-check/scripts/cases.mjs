// The parts that all checks share: combinations, the seeded sample, counts, small cases and groups.
// A check gives only `dimensions` and `run`:
//   dimensions: [{ key, label, plain, values: [{ value, label, why }] }]   `plain` is the index of the plain default.
//   run(v) => { applies, holds, expected, did, cause, unit?, first?, second?, visual? }
// `unit` names the thing that failed, for example one price list in one region. Each finding lists its units.
// As a program: node cases.mjs <bundle.cjs> <out.json> [cases.csv] [limit] [seed]

import fs from "node:fs";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

export const spaceSize = (dims) => dims.reduce((n, d) => n * d.values.length, 1);

/** Case number to value indexes. The last dimension changes fastest. */
export function toIndexes(dims, n) {
  const out = Array.from({ length: dims.length });
  for (let i = dims.length - 1; i >= 0; i--) {
    out[i] = n % dims[i].values.length;
    n = Math.floor(n / dims[i].values.length);
  }
  return out;
}

export const toNumber = (dims, indexes) =>
  indexes.reduce((n, v, i) => n * dims[i].values.length + v, 0);
export const toValues = (dims, indexes) =>
  Object.fromEntries(dims.map((d, i) => [d.key, d.values[indexes[i]].value]));

function seeded(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** All case numbers, or `limit` of them chosen with a fixed seed. */
export function chooseCases(total, limit, seed) {
  if (total <= limit) return { numbers: null, size: total };
  const random = seeded(seed);
  const chosen = new Set();
  while (chosen.size < limit) chosen.add(Math.floor(random() * total));
  return { numbers: [...chosen].sort((a, b) => a - b), size: limit };
}

const distance = (a, b) => a.reduce((n, v, i) => n + (v === b[i] ? 0 : 1), 0);

/** Sets one value at a time to its plain default, and keeps the change if the case still fails. */
export function makeSmall(dims, start, fails) {
  const current = [...start];
  for (let changed = true; changed; ) {
    changed = false;
    dims.forEach((dim, i) => {
      if (current[i] === dim.plain) return;
      const next = [...current];
      next[i] = dim.plain;
      if (fails(next)) {
        current[i] = dim.plain;
        changed = true;
      }
    });
  }
  return current;
}

/** The passing case with the fewest different values. Cases where the rule did not apply do not count. */
export function nearestPass(dims, smallest, passes) {
  let best = null,
    bestScore = Infinity;
  passes((indexes) => {
    const score =
      distance(indexes, smallest) * 1000 + indexes.filter((v, i) => v !== dims[i].plain).length;
    if (score < bestScore) {
      best = [...indexes];
      bestScore = score;
    }
  });
  return best;
}

/** The two dimensions whose grid puts failures and passes in the most separate cells. */
export function chooseGrid(dims, failed, applied) {
  let best = null;
  const usable = dims.map((d, i) => i).filter((i) => dims[i].values.length > 1);
  for (const rows of usable)
    for (const cols of usable) {
      if (rows >= cols) continue;
      const cells = new Map();
      applied.forEach(([indexes, broke]) => {
        const key = indexes[rows] * dims[cols].values.length + indexes[cols];
        const cell = cells.get(key) ?? cells.set(key, [0, 0]).get(key);
        cell[broke ? 0 : 1]++;
      });
      const mixed = [...cells.values()].reduce((n, [f, p]) => n + Math.min(f, p), 0);
      const size = dims[rows].values.length * dims[cols].values.length;
      if (!best || mixed < best.mixed || (mixed === best.mixed && size < best.size))
        best = { rows, cols, mixed, size };
    }
  // The longer list goes down the page.
  if (best && dims[best.rows].values.length < dims[best.cols].values.length)
    [best.rows, best.cols] = [best.cols, best.rows];
  return best && { rows: best.rows, cols: best.cols };
}

/**
 * Runs every case. `outcomes` has one character for each case:
 * '0' the rule did not apply, '1' it held, '2' it broke, '-' not in the sample.
 */
export function analyse(check, { limit = 2_000_000, seed = 1, keepFirst = 5 } = {}) {
  const dims = check.dimensions.map((d) => ({ ...d, plain: d.plain ?? 0 }));
  const total = spaceSize(dims);
  const { numbers, size } = chooseCases(total, limit, seed);
  const outcomes = new Uint8Array(total).fill(45); // '-'
  const answers = new Map();
  const groups = new Map();
  const appliedRows = [];
  let applied = 0,
    broke = 0;
  // The grid choice uses all failing cases and an even part of the rest, so that a large run stays fast.
  const stride = Math.max(1, Math.ceil(size / 100_000));

  const runAt = (indexes) => check.run(toValues(dims, indexes));

  for (let k = 0; k < size; k++) {
    const n = numbers ? numbers[k] : k;
    const indexes = toIndexes(dims, n);
    const result = runAt(indexes);
    const outcome = !result.applies ? "0" : result.holds ? "1" : "2";
    outcomes[n] = outcome.charCodeAt(0);
    if (result.applies) {
      applied++;
      if (outcome === "2" || k % stride === 0) appliedRows.push([indexes, outcome === "2"]);
    }
    if (result.first !== undefined) {
      const key = JSON.stringify([result.first, result.second]);
      const cell =
        answers.get(key) ??
        answers
          .set(key, { first: result.first, second: result.second, count: 0, applied: 0, broke: 0 })
          .get(key);
      cell.count++;
      if (result.applies) cell.applied++;
      if (outcome === "2") cell.broke++;
    }
    if (outcome === "2") {
      broke++;
      const group =
        groups.get(result.cause) ??
        groups
          .set(result.cause, {
            cause: result.cause,
            numbers: [],
            units: new Set(),
            shared: indexes.map((v) => new Set([v])),
          })
          .get(result.cause);
      group.numbers.push(n);
      if (result.unit !== undefined) group.units.add(result.unit);
      indexes.forEach((v, i) => group.shared[i].add(v));
    }
  }

  const outcomeText = Buffer.from(outcomes).toString("latin1");
  const describe = (indexes) =>
    dims.map((d, i) => ({ key: d.key, label: d.label, value: d.values[indexes[i]].label }));

  const findings = [...groups.values()]
    .sort((a, b) => b.numbers.length - a.numbers.length)
    .map((group) => {
      const fails = (indexes) => {
        const result = runAt(indexes);
        return result.applies && !result.holds && result.cause === group.cause;
      };
      const small = makeSmall(dims, toIndexes(dims, group.numbers[0]), fails);
      const near = nearestPass(dims, small, (visit) => {
        for (let n = 0; n < total; n++) if (outcomeText[n] === "1") visit(toIndexes(dims, n));
      });
      const result = runAt(small);
      return {
        cause: group.cause,
        count: group.numbers.length,
        units: [...group.units].sort(),
        smallest: describe(small).map((entry, i) => ({
          ...entry,
          differs: near !== null && near[i] !== small[i],
        })),
        nearest:
          near && describe(near).map((entry, i) => ({ ...entry, differs: near[i] !== small[i] })),
        expected: result.expected,
        did: result.did,
        visual: result.visual ?? null,
        shared: group.shared.flatMap((set, i) =>
          set.size === 1 && dims[i].values.length > 1
            ? [{ key: dims[i].key, label: dims[i].label, value: dims[i].values[[...set][0]].label }]
            : [],
        ),
        firstCases: group.numbers
          .slice(0, keepFirst)
          .map((n) => describe(toIndexes(dims, n)).map((e) => e.value)),
      };
    });

  return {
    total,
    tried: size,
    applied,
    broke,
    sample: numbers ? { size, total, seed } : null,
    dimensions: dims.map((d) => ({
      key: d.key,
      label: d.label,
      plain: d.plain,
      values: d.values.map((v) => ({ label: v.label, why: v.why })),
    })),
    outcomes: outcomeText,
    answers: [...answers.values()],
    grid: chooseGrid(dims, broke, appliedRows),
    findings,
  };
}

export function toCsv(dims, outcomes, onlyFailures) {
  const names = { 0: "did not apply", 1: "held", 2: "broke" };
  const cell = (s) => (/[",\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s);
  const lines = [["case", "outcome", ...dims.map((d) => d.label)].map(cell).join(",")];
  for (let n = 0; n < outcomes.length; n++) {
    const o = outcomes[n];
    if (o === "-" || (onlyFailures && o !== "2")) continue;
    lines.push(
      [String(n), names[o], ...toIndexes(dims, n).map((v, i) => dims[i].values[v].label)]
        .map(cell)
        .join(","),
    );
  }
  return lines.join("\n") + "\n";
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const [bundleFile, outFile, csvFile, limit, seed] = process.argv.slice(2);
  const offline = () => {
    throw new Error("The check tried to use the network.");
  };
  globalThis.fetch = offline;
  globalThis.WebSocket = offline;
  const write = (data) => fs.writeFileSync(outFile, JSON.stringify(data));
  try {
    const check = createRequire(import.meta.url)(bundleFile);
    globalThis.__ruleCheckRunning = true;
    const result = analyse(check, {
      ...(limit && { limit: Number(limit) }),
      ...(seed && { seed: Number(seed) }),
    });
    globalThis.__ruleCheckRunning = false;
    result.standInsUsed = [...(globalThis.__ruleCheckUses ?? [])].sort();
    if (csvFile)
      fs.writeFileSync(csvFile, toCsv(result.dimensions, result.outcomes, result.total > 100_000));
    write(result);
  } catch (error) {
    write({
      error: String(error?.stack ?? error)
        .split("\n")
        .slice(0, 6)
        .join("\n"),
    });
    process.exitCode = 1;
  }
}
