// Bundles one check with the real code at a fixed commit. No install is necessary.
// Each npm package gets a stand-in that records its use. Node modules that reach
// the network, the disk or another program also get a stand-in.
import { createRequire, builtinModules } from "node:module";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);

export function findEsbuild() {
  // RULE_CHECK_ESBUILD first, then a normal install seen from the current folder or from this file.
  const from = [process.env.RULE_CHECK_ESBUILD, "esbuild"].filter(Boolean);
  for (const name of from) {
    for (const base of [createRequire(path.join(process.cwd(), "x.js")), require]) {
      try {
        return base(name);
      } catch {
        // Try the next place.
      }
    }
  }
  throw new Error(
    "No esbuild found. Install it, or set RULE_CHECK_ESBUILD to an esbuild package folder.",
  );
}

const DENIED = new Set([
  "child_process",
  "cluster",
  "dgram",
  "dns",
  "dns/promises",
  "fs",
  "fs/promises",
  "http",
  "http2",
  "https",
  "inspector",
  "net",
  "repl",
  "tls",
  "worker_threads",
]);

// A stand-in gives itself for each call. Each use while the check runs is recorded.
const STAND_IN = (name) => `
const used = (globalThis.__ruleCheckUses ??= new Set());
const note = () => { if (globalThis.__ruleCheckRunning) used.add(${JSON.stringify(name)}); };
const handler = {
  get: (t, k) => { if (k === '__esModule' || k === '__ruleCheckStandIn') return true; if (k === 'prototype') return {}; note(); if (k === Symbol.toPrimitive) return () => 'stand-in'; return proxy; },
  apply: () => { note(); return proxy; },
  construct: () => { note(); return proxy; },
};
const proxy = new Proxy(function () {}, handler);
module.exports = proxy;`;

/**
 * @param {object} options entry, outfile, aliases {'@code': dir}, realPackages [name], nodeModules dir
 * @returns {string[]} the names of the stand-ins in the bundle
 */
export async function bundle({
  entry,
  outfile,
  aliases = {},
  realPackages = [],
  nodeModules = [],
}) {
  const esbuild = findEsbuild();
  const standIns = new Set();
  const plugin = {
    name: "rule-check",
    setup(build) {
      build.onResolve({ filter: /^@(code|data)(\/|$)/ }, async (args) => {
        const [head, ...rest] = args.path.split("/");
        const base = aliases[head];
        if (!base) return { errors: [{ text: `No folder for ${head}` }] };
        return build.resolve("./" + rest.join("/"), { resolveDir: base, kind: args.kind });
      });
      build.onResolve({ filter: /.*/ }, async (args) => {
        // Go has no lookahead in a filter, so the tests are here.
        if (
          /^(\.|\/|@(code|data)(\/|$))/.test(args.path) ||
          args.kind === "entry-point" ||
          args.pluginData === "skip"
        )
          return undefined;
        const bare = args.path.replace(/^node:/, "");
        if (builtinModules.includes(bare)) {
          if (!DENIED.has(bare)) return { path: args.path, external: true };
          standIns.add(bare);
          return { path: bare, namespace: "stand-in" };
        }
        if (realPackages.some((name) => bare === name || bare.startsWith(name + "/")))
          return undefined;
        // Some repos import their own files as 'src/...'. These are real files, not packages.
        const root = aliases["@code"];
        if (root && fs.existsSync(path.join(root, args.path.split("/")[0]))) {
          return build.resolve("./" + args.path, {
            resolveDir: root,
            kind: args.kind,
            pluginData: "skip",
          });
        }
        standIns.add(args.path);
        return { path: args.path, namespace: "stand-in" };
      });
      build.onLoad({ filter: /.*/, namespace: "stand-in" }, (args) => ({
        contents: STAND_IN(args.path),
        loader: "js",
      }));
    },
  };
  await esbuild.build({
    entryPoints: [entry],
    outfile,
    bundle: true,
    platform: "node",
    format: "cjs",
    plugins: [plugin],
    logLevel: "silent",
    nodePaths: nodeModules,
    tsconfigRaw: { compilerOptions: { experimentalDecorators: true } },
  });
  // esbuild's interop copies a module's own keys, and a stand-in has none. Keep a stand-in as it is.
  const source = fs
    .readFileSync(outfile, "utf8")
    .replace(
      "var __toESM = (",
      "var __toESM = (m, ...rest) => (m && m.__ruleCheckStandIn ? m : __toESMReal(m, ...rest));\nvar __toESMReal = (",
    );
  fs.writeFileSync(outfile, source);
  return [...standIns].sort();
}
