// Starts the list with a home folder of its own and opens its pages in a browser.
// BROWSER picks chromium, firefox or webkit.
const { spawn, execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const playwright = require("playwright");

const TESTS = path.join(__dirname, "..");
const SKILL = path.join(TESTS, "..", "skills", "pr-review-guide");
const SERVE = path.join(SKILL, "serve.py");
class Lab {
  static async open() {
    const lab = new Lab();
    lab.home = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), "prg-")));
    lab.guides = path.join(lab.home, "pr-review-guides");
    fs.mkdirSync(lab.guides);
    lab.browser = await playwright[process.env.BROWSER || "chromium"].launch();
    lab.port = 20000 + Math.floor(Math.random() * 30000);
    lab.outside = [];
    await lab.fresh();
    return lab;
  }

  // A reader who saved nothing, in a browser that remembers nothing.
  async fresh() {
    fs.rmSync(path.join(this.guides, ".prg-reader"), { recursive: true, force: true });
    await this.context?.close();
    this.context = await this.browser.newContext({ viewport: { width: 1280, height: 720 } });
    this.context.setDefaultTimeout(15_000);
    // Nothing in these tests may reach another computer. What tries to is written down.
    await this.context.route(/^(?!http:\/\/(127\.0\.0\.1|localhost)[:/])/, (route) => {
      const url = route.request().url();
      if (/^(file|data|blob):/.test(url)) return route.continue();
      this.outside.push(url);
      return route.abort();
    });
  }

  guide(name, title = "Reissue cards", hostile = "") {
    const file = path.join(this.guides, name);
    const text = path.join(this.home, "hostile.txt");
    fs.writeFileSync(text, hostile);
    const more = hostile ? ["--hostile", text] : [];
    execFileSync("python3", [path.join(TESTS, "sample.py"), file, "--title", title, ...more]);
    return file;
  }

  // Two versions of the guide of a made-up pull request, and a copy of its code.
  versions() {
    const out = path.join(this.home, "versions");
    if (!fs.existsSync(out)) execFileSync("python3", [path.join(TESTS, "lab.py"), out]);
    return out;
  }

  // What a reader saved, as it is on disk.
  reader(name) {
    const file = path.join(this.guides, ".prg-reader", `${name}.json`);
    return JSON.parse(fs.readFileSync(file, "utf8"));
  }

  // Runs one of the tools with this lab's home folder.
  tool(name, ...args) {
    const env = { ...process.env, HOME: this.home, XDG_STATE_HOME: "", XDG_CONFIG_HOME: "" };
    return execFileSync("python3", [path.join(SKILL, name), ...args], { env, encoding: "utf8" });
  }

  // Resolves to the printed address.
  async start(...args) {
    const env = { ...process.env, HOME: this.home, XDG_STATE_HOME: "", XDG_CONFIG_HOME: "" };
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
