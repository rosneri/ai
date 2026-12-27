// Renders each combination of values in a headless browser and applies one look rule.
// It gives the same result shape as cases.mjs, so the findings, faults and page work the same.
// Checks of views are a sample above `limit` cases (default 2000), because each case is a render.

import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle, findPackage } from "./bundle.mjs";
import { analyse, chooseCases, spaceSize, toCsv, toIndexes, toNumber } from "./cases.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const HEIGHT = 700;

export async function runScreens({
  entry,
  work,
  label,
  codeDir,
  config,
  rule,
  nodeModules,
  csvFile,
  shotsDir,
}) {
  const wrapper = path.join(work, `${label}.browser.ts`);
  fs.writeFileSync(
    wrapper,
    `import * as check from ${JSON.stringify(entry)};\n(window as any).__check = check;\n`,
  );
  const outfile = path.join(work, `${label}.browser.js`);
  const standIns = await bundle({
    entry: wrapper,
    outfile,
    aliases: { "@code": codeDir },
    paths: config.aliases ?? {},
    realPackages: config.realPackages ?? [],
    nodeModules,
    browser: true,
  });
  const cssFile = outfile.replace(/\.js$/, ".css");
  const styles = [
    ...(config.styles ?? []).map((file) => path.resolve(codeDir, file)),
    ...(fs.existsSync(cssFile) ? [cssFile] : []),
  ].map((file) => fs.readFileSync(file, "utf8"));

  const playwright = findPackage("RULE_CHECK_PLAYWRIGHT", ["playwright", "@playwright/test"]);
  const browser = await playwright.chromium.launch();
  try {
    const context = await browser.newContext({ viewport: { width: 1024, height: HEIGHT } });
    const blocked = new Set();
    await context.route("**/*", (route) => {
      blocked.add(route.request().url());
      return route.abort();
    });
    const page = await context.newPage();
    let errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
    await page.setContent(
      '<!doctype html><html><head><meta charset="utf-8"><style>body{margin:0;padding:8px;font-family:system-ui,sans-serif}</style></head><body></body></html>',
    );
    for (const content of styles) await page.addStyleTag({ content });
    await page.addScriptTag({ path: path.join(here, "screens-page.js") });
    await page.addScriptTag({ path: outfile });
    if (errors.length) throw new Error(`The check file did not load: ${errors[0]}`);

    const meta = await page.evaluate(() => window.__meta());
    const total = spaceSize(meta);
    const limit = config.limit ?? 2000;
    const seed = config.seed ?? 1;
    const { numbers, size } = chooseCases(total, limit, seed);
    const valueOf = (indexes, key) => {
      const i = meta.findIndex((d) => d.key === key);
      return i < 0 ? null : meta[i].values[indexes[i]].value;
    };

    async function show(indexes) {
      await page.setViewportSize({ width: valueOf(indexes, "width") ?? 1024, height: HEIGHT });
      await page.emulateMedia({ colorScheme: valueOf(indexes, "theme") ?? "light" });
      errors = [];
      const thrown = await page.evaluate((at) => window.__show(at), indexes);
      if (thrown) errors.push(thrown);
      return page.evaluate(([look, seen]) => window.__lookAt(look, seen), [rule.look, errors]);
    }

    async function shoot(marked) {
      if (marked) await page.evaluate(() => window.__mark(true));
      const height = Math.min(HEIGHT, Math.ceil(await page.evaluate(() => window.__height())) + 10);
      const image = await page.screenshot({
        clip: { x: 0, y: 0, width: page.viewportSize().width, height },
      });
      if (marked) await page.evaluate(() => window.__mark(false));
      return image;
    }

    const results = new Map();
    const gallery = [];
    const withGallery = shotsDir && size <= (config.gallery ?? 600);
    if (shotsDir) fs.mkdirSync(shotsDir, { recursive: true });
    const deadline = Date.now() + (config.timeoutSeconds ?? 600) * 1000;
    for (let k = 0; k < size; k++) {
      if (Date.now() > deadline) throw new Error(`Time limit after ${k} of ${size} views.`);
      const n = numbers ? numbers[k] : k;
      const indexes = toIndexes(meta, n);
      const found = await show(indexes);
      results.set(n, found);
      const failed = found.applies && !found.holds;
      // Above the gallery size, only the first failing views are kept.
      if (shotsDir && (withGallery || (failed && gallery.length < 100))) {
        fs.writeFileSync(path.join(shotsDir, `${n}.png`), await shoot(failed));
        gallery.push({
          src: `shots/${path.basename(shotsDir)}/${n}.png`,
          outcome: !found.applies ? "0" : found.holds ? "1" : "2",
          labels: indexes.map((v, i) => meta[i].values[v].label),
        });
      }
    }

    const dimensions = meta.map((d) => ({
      ...d,
      values: d.values.map((v, i) => ({ value: i, label: v.label, why: v.why })),
    }));
    const unrendered = { applies: false, holds: true };
    const result = analyse(
      {
        dimensions,
        run: (v) =>
          results.get(
            toNumber(
              meta,
              meta.map((d) => v[d.key]),
            ),
          ) ?? unrendered,
      },
      { limit, seed },
    );

    if (shotsDir) {
      const indexesOf = (entries) =>
        entries.map((e, i) => meta[i].values.findIndex((v) => v.label === e.value));
      const picture = async (title, entries, marked) => {
        await show(indexesOf(entries));
        return { title, src: `data:image/png;base64,${(await shoot(marked)).toString("base64")}` };
      };
      for (const finding of result.findings) {
        const shots = [await picture("✗ Fails", finding.smallest, true)];
        if (finding.nearest) shots.push(await picture("✓ Passes", finding.nearest, false));
        finding.visual = { type: "shots", shots };
      }
      result.gallery = gallery;
      result.galleryHas = withGallery ? "all views" : "the first failing views only";
    }
    if (csvFile)
      fs.writeFileSync(csvFile, toCsv(result.dimensions, result.outcomes, result.total > 100_000));
    result.standInsUsed = await page.evaluate(() => [...(globalThis.__ruleCheckUses ?? [])]);
    if (blocked.size) result.standInsUsed.push("network");
    return { result, standIns: [...standIns, ...(blocked.size ? ["network"] : [])] };
  } finally {
    await browser.close();
  }
}
