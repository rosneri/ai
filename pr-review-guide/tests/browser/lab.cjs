// Starts the list with a home folder of its own and opens its pages in a browser.
// BROWSER picks chromium, firefox or webkit.
const { spawn, execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const playwright = require("playwright");

const TESTS = path.join(__dirname, "..");
const SERVE = path.join(TESTS, "..", "skills", "pr-review-guide", "serve.py");
const LIBRARIES = {
  "mermaid@11": "mermaid",
  "diff2html@3": "diff2html",
  "@highlightjs/cdn-assets@11": "@highlightjs/cdn-assets",
};
const TYPES = { ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css" };

// The page loads these from the internet. The tests use the installed copies.
async function library(route) {
  const url = route.request().url();
  for (const [name, folder] of Object.entries(LIBRARIES)) {
    const start = `https://cdn.jsdelivr.net/npm/${name}/`;
    if (!url.startsWith(start)) continue;
    const root = path.join(path.dirname(require.resolve("playwright/package.json")), "..");
    const file = path.join(process.env.LIBRARIES || root, folder, url.slice(start.length));
    if (!fs.existsSync(file)) break;
    const headers = { "access-control-allow-origin": "*" };
    return route.fulfill({ path: file, contentType: TYPES[path.extname(file)], headers });
  }
  return route.abort();
}

class Lab {
  static async open() {
    const lab = new Lab();
    lab.home = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "prg-")));
    lab.guides = path.join(lab.home, "pr-review-guides");
    fs.mkdirSync(lab.guides);
    lab.browser = await playwright[process.env.BROWSER || "chromium"].launch();
    lab.context = await lab.browser.newContext({ viewport: { width: 1280, height: 720 } });
    await lab.context.route("https://cdn.jsdelivr.net/**", library);
    lab.port = 20000 + Math.floor(Math.random() * 30000);
    return lab;
  }

  guide(name, title = "Reissue cards") {
    const file = path.join(this.guides, name);
    execFileSync("python3", [path.join(TESTS, "sample.py"), file, "--title", title]);
    return file;
  }

  // Resolves to the printed address.
  async start(...args) {
    const env = { ...process.env, HOME: this.home, XDG_STATE_HOME: "" };
    this.list = spawn("python3", ["-u", SERVE, ...args, "--port", String(this.port)], { env });
    this.list.stderr.resume();
    const [line] = await new Promise((resolve) =>
      this.list.stdout.once("data", (d) => resolve([d])),
    );
    return String(line).trim();
  }

  async stop() {
    if (!this.list || this.list.exitCode !== null) return;
    const ended = new Promise((resolve) => this.list.once("exit", resolve));
    this.list.kill();
    await ended;
  }

  async page(url) {
    const page = await this.context.newPage();
    page.errors = [];
    page.on("pageerror", (error) => page.errors.push(String(error)));
    await page.goto(url);
    return page;
  }

  async close() {
    await this.browser.close();
    await this.stop();
    fs.rmSync(this.home, { recursive: true, force: true });
  }
}

module.exports = { Lab };
