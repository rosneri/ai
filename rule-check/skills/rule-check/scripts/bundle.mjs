// Bundles one check with the real code at a fixed commit. No install is necessary.
// Each npm package gets a stand-in that records its use. Node modules that reach
// the network, the disk or another program also get a stand-in.
import { spawnSync } from "node:child_process";
import { createRequire, builtinModules } from "node:module";
import fs from "node:fs";
import path from "node:path";

const require = createRequire(import.meta.url);

/**
 * The package in the variable first. Then a normal install seen from the current folder, from this
 * file, or from the global npm folder.
 */
export function findPackage(variable, names) {
  const bases = [createRequire(path.join(process.cwd(), "x.js")), require];
  const wanted = [process.env[variable], ...names].filter(Boolean);
  const find = () => {
    for (const name of wanted) {
      for (const base of bases) {
        try {
          return base(name);
        } catch {
          // Try the next place.
        }
      }
    }
    return null;
  };
  let found = find();
  if (!found) {
    const root = spawnSync("npm", ["root", "-g"], { encoding: "utf8" }).stdout?.trim();
    if (root) bases.push(createRequire(path.join(root, "x.js")));
    for (const name of names) if (root) wanted.push(path.join(root, name));
    found = find();
  }
  if (found) return found;
  throw new Error(
    `No ${names[0]} found. Install it, or set ${variable} to a ${names[0]} package folder.`,
  );
}

export const findEsbuild = () => findPackage("RULE_CHECK_ESBUILD", ["esbuild"]);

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
  paths = {},
  browser = false,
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
        // In a browser bundle, a real package brings its own dependencies.
        if (browser && args.importer.includes(`${path.sep}node_modules${path.sep}`))
          return undefined;
        // Path aliases of the repo, for example { "@": "src" }.
        const alias = Object.keys(paths).find((a) => args.path.startsWith(a + "/"));
        if (alias)
          return build.resolve("./" + path.join(paths[alias], args.path.slice(alias.length + 1)), {
            resolveDir: aliases["@code"],
            kind: args.kind,
            pluginData: "skip",
          });
        const bare = args.path.replace(/^node:/, "");
        if (builtinModules.includes(bare)) {
          if (!browser && !DENIED.has(bare)) return { path: args.path, external: true };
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
    platform: browser ? "browser" : "node",
    format: browser ? "iife" : "cjs",
    ...(browser && {
      jsx: "automatic",
      define: { "process.env.NODE_ENV": '"development"', "import.meta.env": "{}" },
      loader: {
        ".module.css": "local-css",
        ".svg": "dataurl",
        ".png": "dataurl",
        ".jpg": "dataurl",
        ".woff": "dataurl",
        ".woff2": "dataurl",
      },
    }),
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
