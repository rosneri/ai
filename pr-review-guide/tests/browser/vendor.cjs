// The guide page uses copies of these libraries. --check compares them with the installed
// packages, --write replaces them.
const fs = require("node:fs");
const path = require("node:path");

const VENDOR = path.join(__dirname, "..", "..", "skills", "pr-review-guide", "vendor");
const PACKAGES = process.env.LIBRARIES || path.join(__dirname, "node_modules");
const FILES = [
  ["mermaid", "dist/mermaid.min.js", "mermaid", ".min.js"],
  ["diff2html", "bundles/js/diff2html-ui-base.min.js", "diff2html", ".min.js"],
  ["diff2html", "bundles/css/diff2html.min.css", "diff2html", ".min.css"],
  ["@highlightjs/cdn-assets", "highlight.min.js", "highlight", ".min.js"],
];

const wanted = new Map(
  FILES.map(([name, file, short, end]) => {
    const folder = path.join(PACKAGES, name);
    const { version } = JSON.parse(fs.readFileSync(path.join(folder, "package.json"), "utf8"));
    return [`${short}-${version}${end}`, fs.readFileSync(path.join(folder, file))];
  }),
);
const present = fs.readdirSync(VENDOR).filter((name) => /\.(js|css)$/.test(name));

if (process.argv.includes("--write")) {
  for (const name of present) fs.rmSync(path.join(VENDOR, name));
  for (const [name, bytes] of wanted) fs.writeFileSync(path.join(VENDOR, name), bytes);
  console.log([...wanted.keys()].join("\n"));
} else {
  const wrong = [...new Set([...wanted.keys(), ...present])].filter((name) => {
    const file = path.join(VENDOR, name);
    return !fs.existsSync(file) || !wanted.get(name)?.equals(fs.readFileSync(file));
  });
  if (wrong.length) {
    console.error(`Not the published library: ${wrong.join(", ")}`);
    process.exit(1);
  }
  console.log("The bundled libraries are the published ones.");
}
