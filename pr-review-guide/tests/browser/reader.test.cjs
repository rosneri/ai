// What a reader saves: marks, questions and the place, and what is new since they were here.
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const { after, afterEach, before, test } = require("node:test");
const { Lab } = require("./lab.cjs");

const NAME = "acme-api-7";
let lab;
let versions;
let file;
before(async () => {
  lab = await Lab.open();
  versions = lab.versions();
  file = path.join(lab.guides, "guide-api-7.html");
});
afterEach(async () => {
  for (const page of lab.context.pages()) await page.close();
  await lab.stop();
  await lab.fresh();
});
after(() => lab.close());

const show = (name) => fs.copyFileSync(path.join(versions, `${name}.html`), file);
async function open(name = "first") {
  show(name);
  const page = await lab.page(await lab.start(file));
  await page.locator("main").waitFor();
  return page;
}
const button = (page, name) => page.getByRole("button", { name, exact: true });
const mark = (page, item) => page.locator(`${item} .markread[aria-pressed]`).first();
const isRead = async (page, item) =>
  (await mark(page, item).getAttribute("aria-pressed")) === "true";
const to = (page, view) => page.locator(`#views a[data-view=${view}]`).click();
const toDetailed = (page) => to(page, "detailed");
const FILE = "#f-src-card-repository-ts";
const SPEC = "#f-src-card-repository-spec-ts";

async function onDisk(check) {
  for (let count = 0; count < 50; count += 1) {
    try {
      if (check(lab.reader(NAME))) return;
    } catch {
      // Not written yet.
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  assert.fail(`not on disk: ${check}`);
}

test("a mark stays in another browser, after a restart and under another file name", async () => {
  let page = await open();
  await toDetailed(page);
  assert.equal(await page.locator("#news").isVisible(), false, "a first guide has no news");
  await mark(page, FILE).click();
  assert.ok(await isRead(page, FILE));
  assert.equal(await isRead(page, "#files > .marks"), false);
  await onDisk((saved) => Object.keys(saved.read).length === 1);
  await lab.stop();
  await page.close();
  const kept = path.join(lab.guides, ".prg-reader", `${NAME}.json`);
  const text = fs.readFileSync(kept, "utf8");
  await lab.fresh(); // Another browser. It also clears the folder, so put the file back.
  fs.mkdirSync(path.dirname(kept));
  fs.writeFileSync(kept, text);
  const other = path.join(lab.guides, "renamed.html");
  fs.renameSync(file, other);
  page = await lab.page(await lab.start(other));
  await toDetailed(page);
  assert.ok(await isRead(page, FILE));
  await mark(page, FILE).click();
  await onDisk((saved) => Object.keys(saved.read).length === 0);
  fs.rmSync(other);
});

test("a section's button marks all of it", async () => {
  const page = await open();
  await toDetailed(page);
  await mark(page, "#files > .marks").click();
  assert.ok((await isRead(page, FILE)) && (await isRead(page, SPEC)));
  assert.equal(await page.locator("#files").evaluate((section) => section.open), true);
  await page.locator("#toc a.isread", { hasText: "reading order" }).waitFor();
});

test("a new version shows what is new until it is marked as read", async () => {
  const page = await open();
  await toDetailed(page);
  for (const item of [FILE, SPEC]) await mark(page, item).click();
  await onDisk((saved) => Object.keys(saved.read).length === 2);
  show("second"); // The open page follows.
  await page.getByRole("link", { name: "What is new (6)" }).click();
  await page.getByText("Since you last read: 5 changed, 1 settled").waitFor();
  assert.equal(await isRead(page, FILE), false, "its code changed");
  assert.ok(await isRead(page, SPEC), "its code is the same");
  assert.equal(await page.locator("#news li:visible").count(), 3, "the most important first");
  await page.locator("#news summary", { hasText: "more" }).click();
  await page.locator("#news li", { hasText: "Settled" }).getByText("Transfers read").waitFor();
  await page.locator("#news a", { hasText: "src/card.repository.ts" }).click();
  await page.waitForFunction((hash) => location.hash === hash, FILE);
  await mark(page, FILE).click();
  await page.getByText("Since you last read: 4 changed, 1 settled").waitFor({ state: "attached" });
  await to(page, "start");
  await page.locator("#news").getByText("1 commit since the version before").click();
  await page.locator("#news").getByText("limit the wait").waitFor();
  await button(page, "Mark all as read").click();
  assert.equal(await page.locator("#news").isVisible(), false);
  await page.reload();
  assert.equal(await page.locator("#news").isVisible(), false);
  // The version before has the old text, so what was read there is read again.
  show("first");
  await page.waitForFunction(() => !document.querySelector("[data-news]"));
  assert.ok(await isRead(page, SPEC));
});

test("the first screen goes on where the reader stopped, and an update keeps half a text", async () => {
  const page = await open();
  await toDetailed(page);
  await page.locator("#toc a", { hasText: "What matters" }).click();
  await onDisk((saved) => saved.place === "#matters");
  const other = await lab.page(page.url().split("#")[0]);
  await other
    .getByRole("link", { name: "Continue where you stopped: Detailed, What matters" })
    .click();
  await other.waitForFunction(() => location.hash === "#matters");
  assert.ok(await other.locator("#matters summary").first().isVisible());
  await other.close();
  await page.locator("#risks li").first().selectText();
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill("Half a th");
  show("second");
  await button(page, "Show the new version").waitFor();
  assert.equal(await page.getByPlaceholder("Your question").inputValue(), "Half a th");
  await button(page, "Show the new version").click();
  await page.getByText("Your unfinished question is kept").waitFor();
});

test("a question is open until it is closed", async () => {
  const page = await open();
  await to(page, "lesson");
  await page.locator(".step:visible li").first().selectText();
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill("Why?");
  await button(page, "Add").click();
  await button(page, "Questions 1").click();
  await button(page, "Close question").click();
  await button(page, "Questions 0").waitFor();
  await page.getByText("Closed (1)").click();
  await button(page, "Open again").click();
  await button(page, "Questions 1").waitFor();
  await onDisk((saved) => saved.questions[0].closed === false);
});

test("what is marked while the list is stopped is saved when it is back", async () => {
  const page = await open();
  await toDetailed(page);
  await mark(page, SPEC).click();
  await onDisk((saved) => Object.keys(saved.read).length === 1);
  await lab.stop();
  await mark(page, FILE).click();
  assert.ok(await isRead(page, FILE));
  await page.getByText("The review list has stopped").waitFor();
  await lab.start(file);
  await onDisk((saved) => Object.keys(saved.read).length === 2);
});

test("code opens on GitHub when the copy is not there or differs", async () => {
  const page = await open();
  await toDetailed(page);
  const [tab] = await Promise.all([
    page.waitForEvent("popup"),
    page.locator("#matters .basis a.file").first().click(),
  ]);
  await tab.close();
  assert.match(lab.outside.at(-1), /^https:\/\/github\.com\/acme\/api\/blob\/\w+\/src\/card/);
});

test("a row of the table is also on its box in the diagram", async () => {
  const page = await open();
  await toDetailed(page);
  await page.locator("#impact svg").first().waitFor();
  await page.getByRole("button", { name: "Links for CardRepository.reissue" }).click();
  const popover = page.locator(".popover");
  await popover.getByRole("link", { name: "Why, and what could go wrong" }).waitFor();
  assert.equal(await popover.locator("a").count(), 3);
});

async function ask(page, text, question) {
  await to(page, "lesson");
  await page.locator(text).first().selectText();
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill(question);
  await button(page, "Add").click();
}

test("a question that was copied and deleted at once stays deleted", async () => {
  const page = await open();
  for (const question of ["One?", "Two?"]) await ask(page, ".step:visible li", question);
  await button(page, "Questions 2").click();
  await button(page, "Copy for Claude").first().click();
  await button(page, "Delete").first().click();
  await button(page, "Questions 1").waitFor();
  await page.waitForTimeout(1500);
  await page.reload();
  await button(page, "Questions 1").click();
  await page.locator("#askpanel").getByText("Two?").waitFor();
  assert.deepEqual(page.errors, []);
});

test("what cannot be saved stays in the browser until it can", async () => {
  const page = await open();
  const folder = path.join(lab.guides, ".prg-reader");
  fs.writeFileSync(folder, "not a folder");
  await ask(page, ".step:visible li", "Why?");
  await page.getByText("This browser keeps it and tries again.").first().waitFor();
  await page.reload();
  await button(page, "Questions 1").waitFor();
  fs.rmSync(folder);
  await page.reload();
  await onDisk((saved) => saved.questions[0].question === "Why?");
});

test("two tabs keep what each of them could not send", async () => {
  const page = await open();
  await toDetailed(page);
  const other = await lab.page(page.url().split("#")[0]);
  await toDetailed(other);
  await onDisk((saved) => saved.place);
  await lab.stop();
  await mark(page, FILE).click();
  await mark(other, SPEC).click();
  await page.close();
  await other.close();
  await lab.page(await lab.start(file));
  await onDisk((saved) => Object.keys(saved.read).length === 2);
});

test("a guide with news opens at its top", async () => {
  const page = await open();
  await toDetailed(page);
  await page.locator("#toc a", { hasText: "What matters" }).click();
  await onDisk((saved) => saved.place === "#matters");
  await page.close();
  show("second");
  const next = await lab.page(`http://127.0.0.1:${lab.port}${new URL(page.url()).pathname}`);
  await next.locator("#news").waitFor();
  await next.waitForTimeout(500);
  assert.equal(await next.evaluate(() => scrollY), 0);
});

test("the last part of the guide is saved as the place", async () => {
  const page = await open();
  await toDetailed(page);
  await page.locator("#toc a").last().click();
  await onDisk((saved) => saved.place === "#modules");
  // Moved without the wheel or a key, as with the scroll bar.
  await page.evaluate(() => document.querySelector("#matters").scrollIntoView());
  await onDisk((saved) => saved.place === "#matters");
});

test("a question about a line that stays has its new number", async () => {
  const page = await open();
  await toDetailed(page);
  const lines = page.locator("#matters .snipwrap .d2h-cntx .d2h-code-line-ctn");
  await lines.last().selectText();
  const number = await lines.last().evaluate((line) => {
    return line.closest("tr").querySelector(".line-num2").textContent.trim();
  });
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill("This one?");
  await button(page, "Add").click();
  await onDisk((saved) => {
    const { ref } = saved.questions[0];
    return ref.lines[0] === Number(number) && ref.code.endsWith(`#L${number}`);
  });
});

test("long text in another alphabet, and questions from an old version, are saved", async () => {
  let page = await open();
  await page.evaluate(() => {
    const old = [
      { section: "Lesson", excerpt: "я".repeat(42000), question: "Long?" },
      { section: "Lesson", excerpt: "short", question: "Short?" },
    ];
    localStorage.setItem(`prg-ask:${location.pathname}`, JSON.stringify(old));
  });
  await page.reload();
  await onDisk((saved) => saved.questions.length === 2);
  await toDetailed(page);
  await mark(page, FILE).click();
  await onDisk((saved) => Object.keys(saved.read).length === 1);
  await page.close();
  page = await lab.page(page.url());
  await button(page, "Questions 2").waitFor();
});
