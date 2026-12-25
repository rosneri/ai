const assert = require("node:assert");
const fs = require("node:fs");
const { after, afterEach, before, test } = require("node:test");
const { Lab } = require("./lab.cjs");

let lab;
before(async () => {
  lab = await Lab.open();
});
afterEach(async () => {
  for (const page of lab.context.pages()) await page.close();
  await lab.stop();
});
after(() => lab.close());

const change = (file, from, to) =>
  fs.writeFileSync(file, fs.readFileSync(file, "utf8").replaceAll(from, to));

// Opens the box for a question, the way a reader does.
async function ask(page, text) {
  await page.locator("#views a[data-view=lesson]").click();
  await page.getByRole("heading", { level: 2 }).first().selectText();
  await page.keyboard.press("Alt+q");
  await page.locator("#askpop textarea").fill(text);
}

test("an open guide shows its new version", async () => {
  const file = lab.guide("guide-api-1.html", "First title");
  const page = await lab.page(await lab.start(file));
  await page.getByRole("heading", { level: 1, name: "First title" }).waitFor();
  change(file, "First title", "Second title");
  await page.getByRole("heading", { level: 1, name: "Second title" }).waitFor();
  assert.deepStrictEqual(page.errors, []);
});

test("an update keeps a half-typed question", async () => {
  const file = lab.guide("guide-api-1.html", "First title");
  const page = await lab.page(await lab.start(file));
  await ask(page, "Why a lock?");
  change(file, "First title", "Second title");
  await page.getByText("This guide was updated").waitFor();
  assert.equal(await page.locator("#askpop textarea").inputValue(), "Why a lock?");
  await page.getByRole("button", { name: "Show the new version" }).click();
  await page.locator(".guidetitle", { hasText: "Second title" }).waitFor();
});

test("a stopped list leaves the guide open and says how to start again", async () => {
  const file = lab.guide("guide-api-1.html");
  const url = await lab.start(file);
  const page = await lab.page(url);
  await ask(page, "Why a lock?");
  await lab.stop();
  await page.getByText("The review list has stopped").waitFor();
  const command = await page.locator(".prg-live code").innerText();
  assert.match(
    command,
    new RegExp(`^python3 \\S+serve\\.py \\S+guide-api-1\\.html --port ${lab.port}$`),
  );
  await page.getByRole("button", { name: "Hide" }).click();
  await page.locator("[data-prg-home]").click();
  assert.equal(page.url().split("#")[0], url);
  await page.getByText("The review list has stopped").waitFor();
  assert.equal(await page.locator("#askpop textarea").inputValue(), "Why a lock?");

  await lab.start();
  await page.getByText("The review list has stopped").waitFor({ state: "hidden" });
  assert.equal(await page.locator("#askpop textarea").inputValue(), "Why a lock?");
});

test("many open guides do not block the next one", async () => {
  const file = lab.guide("guide-api-1.html");
  const url = await lab.start(file);
  for (let tab = 0; tab < 9; tab += 1) await lab.page(url);
  const pages = lab.context.pages();
  await pages[8].getByRole("heading", { level: 1 }).waitFor();
});

test("the list shows a new guide and keeps the search text", async () => {
  lab.guide("guide-api-1.html", "First title");
  const page = await lab.page(await lab.start());
  await page.getByRole("link", { name: "First title" }).waitFor();
  await page.getByRole("searchbox").fill("title");
  lab.guide("guide-api-2.html", "Other title");
  await page.getByRole("link", { name: "Other title" }).waitFor();
  assert.equal(await page.getByRole("searchbox").inputValue(), "title");
});

test("reading counts as use and an idle page does not", async () => {
  const file = lab.guide("guide-api-1.html");
  const page = await lab.page(await lab.start(file, "--minutes", "0.05"));
  for (let second = 0; second < 5; second += 1) {
    await page.mouse.wheel(0, 50);
    await page.waitForTimeout(1000);
  }
  assert.equal(lab.list.exitCode, null);
  await page.getByText("The review list has stopped").waitFor({ timeout: 15000 });
});
