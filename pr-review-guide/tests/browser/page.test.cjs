// The first screen, risks that open in place, the last screen, guides of each length, and the list.
const assert = require("node:assert");
const fs = require("node:fs");
const path = require("node:path");
const { after, afterEach, before, test } = require("node:test");
const { source: AXE } = require("axe-core");
const { Lab } = require("./lab.cjs");

let lab;
let file;
before(async () => {
  lab = await Lab.open();
  file = path.join(lab.guides, "guide-api-7.html");
});
afterEach(async () => {
  for (const page of lab.context.pages()) await page.close();
  await lab.stop();
  await lab.fresh();
  fs.rmSync(path.join(lab.home, "Developer"), { recursive: true, force: true });
  for (const name of fs.readdirSync(lab.guides)) {
    if (name.endsWith(".html")) fs.rmSync(path.join(lab.guides, name));
  }
});
after(() => lab.close());

const put = (name, to = file) => {
  fs.mkdirSync(path.dirname(to), { recursive: true });
  fs.copyFileSync(path.join(lab.versions(), `${name}.html`), to);
};
async function open(name = "first", place = "") {
  put(name);
  const page = await lab.page((await lab.start(file)) + place);
  await page.locator("main").waitFor();
  return page;
}
const button = (page, name) => page.getByRole("button", { name, exact: true });
const to = (page, view) => page.locator(`#views a[data-view=${view}]`).click();
const saved = async (check) => {
  for (let count = 0; count < 50; count += 1) {
    try {
      if (check(lab.reader("acme-api-7"))) return;
    } catch {
      // Not written yet.
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  assert.fail(`not on disk: ${check}`);
};
const sideways = (page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
const ITEM = "#matters-lock";

test("the first screen says it all without scrolling, also with news", async () => {
  const page = await open();
  const bottom = (selector) =>
    page.locator(selector).evaluate((node) => node.getBoundingClientRect().bottom + scrollY);
  assert.ok((await bottom(".go")) <= 720, "a first visit");
  const names = await page.locator("#start dt").allInnerTexts();
  assert.deepStrictEqual(names, [
    "What it does",
    "Size",
    "Main risk",
    "Start with",
    "Reading time",
  ]);
  await page.getByText(/Covers commit/).waitFor();
  await to(page, "story");
  await saved((one) => one.place);
  put("second");
  await page.getByRole("link", { name: /What is new/ }).click();
  assert.ok((await bottom(".go")) <= 720, "with news");
  await page.getByRole("link", { name: "Continue where you stopped: Story, step 1 of 1" }).click();
  await page.waitForFunction(() => document.body.dataset.view === "story");
  assert.deepStrictEqual(page.errors, []);
});

test("a risk opens where its link is, and goes back", async () => {
  const page = await open();
  const why = page.getByRole("link", { name: "Why", exact: true });
  await why.click();
  assert.equal(await why.getAttribute("aria-expanded"), "true");
  const here = page.locator(`#start ${ITEM}`);
  await here.getByText("The repository locks the row.").waitFor();
  assert.ok(await page.locator("#start").isVisible(), "the reader is still on the first screen");
  await here.getByRole("button", { name: /^Mark as read/ }).click();
  await saved((one) => one.read["matters-lock"]);
  await page.keyboard.press("Escape");
  assert.equal(await here.count(), 0);
  assert.equal(await page.locator(`#matters ${ITEM}`).count(), 1);
  assert.ok(await why.evaluate((link) => link === document.activeElement));
  // From a row of the table, and on to its own place.
  await to(page, "detailed");
  await page.locator("#impact").getByRole("link", { name: "Why, and what could go wrong" }).click();
  await page.locator(`#impact ${ITEM}`).waitFor();
  await button(page, "Show it in its place").click();
  await page.locator(`#matters ${ITEM}`).waitFor();
  assert.equal(await page.locator(".peek").count(), 0);
  assert.deepStrictEqual(page.errors, []);
});

test("a risk is open until the reader closes it, and the note stays", async () => {
  const page = await open();
  await to(page, "end");
  await page.getByRole("heading", { name: "Open risks (3)" }).waitFor();
  const row = page.locator("#end li", { hasText: "A card row is locked" });
  await to(page, "detailed");
  await page.locator(`${ITEM} .markread[aria-pressed]`).click();
  await to(page, "end");
  await page.getByRole("heading", { name: "Open risks (3)" }).waitFor(); // Read is not closed.
  await row.getByRole("button", { name: /^Close this risk/ }).click();
  await page.getByRole("heading", { name: "Open risks (2)" }).waitFor();
  await page.getByLabel("Your own note").fill("Ask about the limit");
  await saved((one) => one.note === "Ask about the limit" && one.closed["matters-lock"]);
  await page.reload();
  await page.getByRole("heading", { name: "Open risks (2)" }).waitFor();
  assert.equal(await page.getByLabel("Your own note").inputValue(), "Ask about the limit");
  await page.getByRole("button", { name: /^Mark as read: src\/card.repository.ts/ }).click();
  await page.getByText("All are marked as read.").waitFor();
  await page.getByText("Closed by you (1)").click();
  await button(page, "Open again: Business logic: A card row is locked").click();
  await page.getByRole("heading", { name: "Open risks (3)" }).waitFor();
  // The code of the risk changes, so a closed one is open again.
  await row.getByRole("button", { name: /^Close this risk/ }).click();
  await saved((one) => one.closed["matters-lock"]);
  put("second");
  await page.getByText("It changed since you closed it.").waitFor();
  assert.ok(!/approve|merge it/i.test(await page.locator("#end").innerText()), "no decision");
});

test("everything works with the keyboard", async () => {
  const page = await open();
  await page.keyboard.press("?");
  await page.getByRole("dialog", { name: "Keys" }).waitFor();
  await page.keyboard.press("Escape");
  await to(page, "detailed");
  await page.locator(`${ITEM} h4`).evaluate((node) => {
    node.tabIndex = -1;
    node.focus();
  });
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill("Who sets it?");
  await button(page, "Add").click();
  await saved((one) => one.questions[0].ref.anchor === "matters-lock");
  // What can be clicked can be reached.
  const lost = await page.evaluate(() =>
    [...document.querySelectorAll("main *, aside *")]
      .filter((node) => node.onclick && node.tabIndex < 0 && node.getClientRects().length)
      .filter((node) => !node.matches(".hasact, .hasact *"))
      .map((node) => node.outerHTML.slice(0, 80)),
  );
  assert.deepStrictEqual(lost, []);
});

test("a tiny pull request gets one page", async () => {
  const page = await open("short");
  assert.equal(await page.locator("#views a").count(), 0);
  for (const text of ["What it does", "What matters", "What is missing", "Your own note"]) {
    await page.getByText(text, { exact: true }).first().waitFor();
  }
  await page.keyboard.press("ArrowRight");
  await page.locator("#toc a[aria-current]", { hasText: "What matters" }).waitFor();
  await page
    .locator(`${ITEM}`)
    .getByRole("button", { name: /^Ask about/ })
    .click();
  await page.getByPlaceholder("Your question").waitFor();
  assert.deepStrictEqual(page.errors, []);
});

test("a very large one is divided into parts", async () => {
  const page = await open("large");
  await page.getByRole("link", { name: "Part 2 of 3: pay" }).click();
  await page.locator("#part-2").getByRole("link", { name: "src/pay/1.ts", exact: true }).waitFor();
  assert.equal(await page.locator("#toc a", { hasText: /^Part/ }).count(), 3);
  await page.locator("#part-2 > .marks .markread").click();
  await page.locator("#toc a.isread", { hasText: "Part 2" }).waitFor();
});

test("a narrow window hides nothing at the side", async () => {
  const page = await open();
  await page.setViewportSize({ width: 390, height: 800 });
  for (const view of ["start", "lesson", "technical", "detailed", "end"]) {
    await to(page, view);
    assert.ok((await sideways(page)) <= 0, view);
  }
  assert.equal(await button(page, "Print").isVisible(), false);
  await to(page, "detailed");
  await button(page, "Menu").click();
  await button(page, "Print").waitFor();
  await page.locator("#toc a", { hasText: "Change impact" }).click();
  assert.equal(await page.locator("#toc").isVisible(), false);
  const cells = await page
    .locator("#impact .stacks td:visible")
    .evaluateAll((all) =>
      all.map((cell) => cell.getBoundingClientRect().right).filter((right) => right > innerWidth),
    );
  assert.deepStrictEqual(cells, []);
});

test("the theme is the computer's until the reader chooses, in the list too", async () => {
  put("first");
  const url = await lab.start();
  const page = await lab.context.newPage();
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto(url);
  const theme = () => page.evaluate(() => document.documentElement.dataset.theme);
  assert.equal(await theme(), "light");
  await page.emulateMedia({ colorScheme: "dark" });
  await page.waitForFunction(() => document.documentElement.dataset.theme === "dark");
  await button(page, "Light mode").click();
  await page.getByRole("link", { name: "Lock the card row" }).click();
  await page.locator("#start").waitFor();
  assert.equal(await theme(), "light");
});

test("the first diagram is there within a second", async () => {
  const page = await open();
  const times = [];
  for (let count = 0; count < 3; count += 1) {
    await page.goto("about:blank");
    await page.goto(`http://127.0.0.1:${lab.port}/g/guide-api-7.html#lesson-the-pieces`);
    const ready = await page.waitForFunction(
      () => document.querySelector(".step:not([hidden]) pre.mm-ready svg") && performance.now(),
    );
    times.push(await ready.jsonValue());
  }
  // The machine of the tests is slower than a laptop.
  assert.ok(Math.min(...times) < (process.env.CI ? 3000 : 1500), `${times.map(Math.round)} ms`);
});

for (const theme of ["light", "dark"]) {
  test(`every page meets WCAG 2.2 AA in the ${theme} theme`, async () => {
    put("second");
    put("short", path.join(lab.guides, "short.html"));
    const url = await lab.start();
    const page = await lab.context.newPage();
    await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
    const check = async (name) => {
      await page.evaluate(AXE);
      const wrong = await page.evaluate(async () => {
        const tags = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
        const { violations } = await window.axe.run(document, { runOnly: tags });
        return violations.flatMap(({ id, nodes }) =>
          nodes.map((node) => `${id}: ${node.html.slice(0, 120)} ${node.any[0]?.message || ""}`),
        );
      });
      assert.deepStrictEqual(wrong, [], name);
    };
    await page.goto(url);
    await page.getByRole("link", { name: "Lock the card row" }).first().waitFor();
    await check("the list");
    await page.goto(`${url}g/nothing`);
    await check("an error");
    await page.goto(`${url}g/short.html`);
    await check("a short guide");
    await page.goto(`${url}g/guide-api-7.html`);
    await check("the first screen");
    await page.getByRole("link", { name: "Why", exact: true }).click();
    await page.locator("#start .card h4").waitFor();
    await page
      .locator("#start .card")
      .getByRole("button", { name: /^Ask about/ })
      .click();
    await page.getByPlaceholder("Your question").fill("Why?");
    await check("an opened risk, and a question");
    await button(page, "Add").click();
    await button(page, "Questions 1").click();
    await check("the questions");
    await page.keyboard.press("Escape");
    await page.keyboard.press("?");
    await check("the keys");
    await page.keyboard.press("Escape");
    for (const view of ["lesson", "detailed", "end"]) {
      await to(page, view);
      if (view !== "end") await page.locator("pre.mm-ready:visible svg").first().waitFor();
      await check(view);
    }
    await page.setViewportSize({ width: 390, height: 800 });
    await to(page, "detailed");
    await button(page, "Menu").click();
    await check("a narrow window");
  });
}

test("the list helps to choose, and does not fold while it is read", async () => {
  put("second");
  const reviews = path.join(lab.home, "Developer", "tickets", "DEV-9", "reviews");
  put("first", path.join(reviews, "guide-api-7.html"));
  fs.utimesSync(path.join(reviews, "guide-api-7.html"), 1000, 1000);
  put("large", path.join(lab.guides, "other.html"));
  const other = path.join(lab.guides, "other.html");
  fs.writeFileSync(other, fs.readFileSync(other, "utf8").replace('data-pr="7"', 'data-pr="12"'));
  const page = await lab.page(await lab.start());
  const row = page.getByRole("article").filter({ hasText: "acme/api #7" }).first();
  await row.getByText("+7 −2, 2 files").waitFor();
  await row.getByText("High", { exact: true }).waitFor();
  await row.getByText("2 open risks").waitFor();
  const search = page.getByRole("searchbox");
  await search.fill("row acme 12 lock");
  await page.getByText("1 of 3 guides").waitFor();
  await search.fill("");
  // A guide that is saved again draws the list again.
  const hide = page.getByRole("button", { name: "Hide: Lock the card row" }).first();
  await hide.focus();
  fs.utimesSync(other, new Date(), new Date());
  await page.waitForTimeout(2500);
  assert.ok(
    await page.evaluate(() => document.activeElement.ariaLabel === "Hide: Lock the card row"),
  );
  await page
    .getByRole("article")
    .filter({ hasText: "acme/api #12" })
    .getByRole("button", { name: /^Hide/ })
    .click();
  await page.getByText("2 guides").waitFor();
  await button(page, "Show hidden (1)").click();
  await page.getByRole("button", { name: /^Show again/ }).click();
  await page.getByText("3 guides").waitFor();
  assert.deepStrictEqual(page.errors, []);
});

test("older guides of one pull request stay unfolded", async () => {
  put("second");
  const old = path.join(lab.guides, "older.html");
  put("first", old);
  fs.utimesSync(old, 1000, 1000);
  const page = await lab.page(await lab.start());
  await page.getByText("1 older guide of this pull request").click();
  const link = page.locator(".older a");
  await link.waitFor();
  fs.utimesSync(file, new Date(), new Date());
  await page.waitForTimeout(2500);
  assert.ok(await link.isVisible());
});

test("a short guide comes back at its place after a reload", async () => {
  const page = await open("short");
  await page.locator("#toc a", { hasText: "The files" }).click();
  await page.reload();
  await page.locator("#files").getByText("One case for the lock.").waitFor();
  await page.goto("about:blank");
  await page.goto(`http://127.0.0.1:${lab.port}/g/guide-api-7.html${ITEM}`);
  await page.locator(ITEM).getByText("Two requests wait").waitFor();
});

test("an item that is open on the last screen stays, and the focus never lands on another risk", async () => {
  const page = await open();
  await to(page, "end");
  const row = page.locator("#end .openlists > ul > li", { hasText: "A card row is locked" });
  await row.getByRole("link", { name: /A card row is locked/ }).click();
  const here = row.locator(ITEM);
  // With the keyboard: in Safari a click does not give a button the focus.
  await here.getByRole("button", { name: /^Mark as read/ }).press("Enter");
  await saved((one) => one.read["matters-lock"]);
  await here.getByText("The repository locks the row.").waitFor();
  assert.match(await page.evaluate(() => document.activeElement.ariaLabel), /^Read: .*A card row/);
  await button(page, "Close").click();
  assert.equal(await page.locator(`#matters ${ITEM}`).count(), 1);
  await row.getByRole("button", { name: /^Close this risk/ }).press("Enter");
  await page.getByRole("heading", { name: "Open risks (2)" }).waitFor();
  assert.equal(await page.evaluate(() => document.activeElement.tagName), "A");
  await page
    .locator("#end")
    .getByRole("link", { name: /A long lock blocks/ })
    .click();
  await page.locator("#end").getByText("Nothing limits it.").waitFor();
  assert.deepStrictEqual(page.errors, []);
});

test("a tab where nothing was typed does not bring an old note back", async () => {
  const one = await open();
  const note = (page) => page.getByLabel("Your own note");
  await to(one, "end");
  await note(one).fill("one");
  await saved((state) => state.note === "one");
  const two = await lab.page(`http://127.0.0.1:${lab.port}/g/guide-api-7.html#end`);
  await note(two).click();
  await note(one).fill("one two");
  await saved((state) => state.note === "one two");
  await two.waitForFunction(() => document.getElementById("note").value === "one two");
  await note(two).blur();
  await two.close();
  await one.waitForTimeout(500);
  assert.equal(lab.reader("acme-api-7").note, "one two");
  // A click right after typing reaches its button.
  await note(one).pressSequentially("!");
  await one
    .locator("#end li", { hasText: "A card row is locked" })
    .getByRole("button", { name: /^Close this risk/ })
    .click();
  await one.getByRole("heading", { name: "Open risks (2)" }).waitFor();
});

test("Detailed goes on where the reader left it", async () => {
  const page = await open();
  await to(page, "detailed");
  await page.locator("#matters .d2h-wrapper").first().waitFor();
  await page.mouse.move(700, 400);
  await page.mouse.wheel(0, 900);
  await page.waitForTimeout(500);
  const top = () => page.locator(ITEM).evaluate((node) => node.getBoundingClientRect().top);
  const before = await top();
  const near = async (name) => {
    await page.waitForTimeout(300);
    assert.ok(Math.abs((await top()) - before) < 30, `${name}: ${await top()}, not ${before}`);
  };
  await to(page, "story");
  await page.goBack();
  await near("Back");
  await to(page, "story");
  await to(page, "detailed");
  await near("the view");
});

test("focus mode and all steps stay after a reload, and Escape closes the last thing first", async () => {
  const page = await open();
  await page.goto(`${page.url().replace(/#.*/, "")}#lesson`);
  await page.locator(".step:visible h2").waitFor();
  await button(page, "Show all steps").click();
  await page.reload();
  await page.getByText("All 2 steps").waitFor();
  await to(page, "detailed");
  await button(page, "Focus mode").click();
  await page.keyboard.press("ArrowRight");
  const bar = page.getByRole("navigation", { name: "Focus mode" });
  await bar.getByText("What matters · Decision").waitFor();
  await saved((one) => one.place === "#matters");
  await page.reload();
  await bar.getByText("What matters · Decision").waitFor();
  await page
    .locator("#matters .focus-cur")
    .getByRole("button", { name: /^Ask about/ })
    .click();
  await page.getByPlaceholder("Your question").waitFor();
  await page.keyboard.press("Escape");
  assert.equal(await page.getByPlaceholder("Your question").isVisible(), false);
  assert.ok(await bar.isVisible());
  await page.keyboard.press("Escape");
  assert.equal(await bar.isVisible(), false);
});

test("each time to read is the same everywhere", async () => {
  const page = await open();
  for (const name of ["Lesson", "Story", "Technical", "Detailed"]) {
    const view = `a[data-view=${name.toLowerCase()}] small`;
    const [aside] = await page.locator(`#views ${view}`).allInnerTexts();
    const [card] = await page.locator(`#start .ways ${view}`).allInnerTexts();
    assert.equal(card.match(/\d+/)[0], aside.match(/\d+/)[0], name);
    const row = await page.locator("#start dd").last().innerText();
    if (name === "Detailed")
      assert.match(row, new RegExp(`^About ${aside.match(/\d+/)[0]} minute`));
  }
});

test("an update keeps the reader at the same lines", async () => {
  const page = await open();
  await to(page, "detailed");
  await page.locator("#files .d2h-wrapper").first().waitFor();
  await page.locator("#toc a", { hasText: "Change impact" }).click();
  await page.mouse.move(700, 400);
  await page.mouse.wheel(0, 200);
  await page.waitForTimeout(500);
  const top = () => page.locator("#impact").evaluate((node) => node.getBoundingClientRect().top);
  const before = await top();
  const text = fs.readFileSync(file, "utf8");
  const more = `<p class="note">${"More words. ".repeat(900)}</p>`;
  fs.writeFileSync(
    file,
    text.replace(/(<details[^>]*id="matters"[^>]*><summary>[^<]*<\/summary>)/, `$1${more}`),
  );
  await page.getByText("More words.").first().waitFor({ state: "attached" });
  await page.waitForTimeout(800);
  assert.ok(Math.abs((await top()) - before) < 30, `${await top()}, not ${before}`);
});

test("Back leaves focus mode for the place before it, and opens a part that was folded", async () => {
  const page = await open();
  await to(page, "detailed");
  await page.locator("#files .d2h-wrapper").first().waitFor();
  await page.mouse.move(700, 400);
  await page.locator("#toc a", { hasText: "The files" }).click();
  await page.mouse.wheel(0, 200);
  await page.waitForTimeout(500);
  const top = () => page.locator("#files").evaluate((node) => node.getBoundingClientRect().top);
  const before = await top();
  // Playwright scrolls the page to reach a button of the sidebar. A reader does not.
  const press = (name) => button(page, name).evaluate((node) => node.click());
  await press("Focus mode");
  await page.keyboard.press("ArrowRight");
  await page.goBack();
  await page.goBack();
  await page.waitForTimeout(400);
  assert.equal(await page.evaluate(() => document.body.classList.contains("focus")), false);
  assert.ok(Math.abs((await top()) - before) < 30, `${await top()}, not ${before}`);
  await page.locator("#toc a", { hasText: "What matters" }).click();
  await press("Fold all");
  await page.goBack();
  await page.waitForTimeout(400);
  assert.ok(Math.abs((await top()) - before) < 30, `folded: ${await top()}, not ${before}`);
});

test("the keyboard goes on where it was after a question", async () => {
  const page = await open();
  await to(page, "detailed");
  const asks = page.locator(ITEM).getByRole("button", { name: /^Ask about/ });
  const back = () => asks.evaluate((node) => node === document.activeElement);
  for (const end of ["Control+Enter", "Escape"]) {
    await asks.focus();
    await page.keyboard.press("Enter");
    await page.getByPlaceholder("Your question").fill("Why?");
    await page.keyboard.press(end);
    assert.ok(await back(), end);
  }
});
