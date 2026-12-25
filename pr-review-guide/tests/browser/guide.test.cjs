// The guide as a reader uses it: every control, on a guide that the list shows.
const assert = require("node:assert");
const fs = require("node:fs");
const { pathToFileURL } = require("node:url");
const { after, afterEach, before, test } = require("node:test");
const { Lab } = require("./lab.cjs");

let lab;
let file;
before(async () => {
  lab = await Lab.open();
});
afterEach(async () => {
  for (const page of lab.context.pages()) await page.close();
  await lab.stop();
  await lab.fresh();
});
after(() => lab.close());

async function open(place = "") {
  file = lab.guide("guide-api-1.html");
  const page = await lab.page((await lab.start(file)) + place);
  await page.locator("main").waitFor();
  return page;
}
const button = (page, name) => page.getByRole("button", { name, exact: true });
const step = (page, name) => page.getByRole("heading", { level: 2, name });
const to = (page, view) => page.locator(`#views a[data-view=${view}]`).click();
const toDetailed = (page) => to(page, "detailed");
const inWindow = (locator) =>
  locator.evaluate((node) => {
    const box = node.getBoundingClientRect();
    const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
    return box.top >= 0 && box.bottom <= innerHeight && node.contains(top);
  });
async function ask(page, target, text) {
  await target.selectText();
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill(text);
  await button(page, "Add").click();
}
// What is on disk, next to the guide.
async function saved(page, name = "acme-api-3318") {
  await page.waitForFunction(() => {
    const waiting = `prg-unsent:${location.pathname}`; // And the name of the tab.
    return !Object.keys(localStorage).some((key) => key.startsWith(waiting));
  });
  return lab.reader(name);
}

test("Back and Next are on the screen in every window and step", async () => {
  const page = await open();
  for (const [width, height] of [
    [1440, 900],
    [1280, 720],
    [1024, 768],
    [700, 600],
    [390, 700],
  ]) {
    await page.setViewportSize({ width, height });
    await page.goto(`${page.url().split("#")[0]}#lesson-1`);
    for (let count = 0; count < 2; count += 1) {
      await page.locator(".step:visible figure svg").waitFor();
      assert.ok(await inWindow(page.locator(".walknav button").nth(1)), `${width}x${height}`);
      await page.locator(".walknav button").nth(1).click();
    }
    assert.ok(
      await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
      `nothing hangs out at ${width}`,
    );
  }
  assert.deepStrictEqual(page.errors, []);
});

test("the browser's Back and Forward go through the guide", async () => {
  const page = await open();
  await to(page, "lesson");
  await step(page, "The pieces").waitFor();
  await button(page, "Next").click();
  await step(page, "Today").waitFor();
  await toDetailed(page);
  await page.locator("#matters").waitFor();
  await page.goBack();
  await step(page, "Today").waitFor();
  await page.goBack();
  await step(page, "The pieces").waitFor();
  await page.goBack();
  await page.getByText("What it does").waitFor();
  await page.goForward();
  await page.goForward();
  await step(page, "Today").waitFor();
  await page.reload();
  await step(page, "Today").waitFor();
});

test("every way to read ends on the last screen, with the keyboard too", async () => {
  const page = await open();
  const last = page.getByRole("heading", { level: 2, name: "What is open" });
  for (let count = 0; count < 5; count += 1) await page.keyboard.press("ArrowRight");
  await step(page, "Where to look").waitFor();
  await button(page, "Finish").click();
  await last.waitFor();
  await page.keyboard.press("ArrowLeft");
  await step(page, "Where to look").waitFor();
  for (const view of ["story", "technical"]) {
    await to(page, view);
    while (!(await last.isVisible())) await page.keyboard.press("ArrowRight");
  }
  await toDetailed(page);
  await last.waitFor();
  await to(page, "lesson");
  await button(page, "Show all steps").click();
  assert.equal(await page.locator("#lesson .step:visible").count(), 5);
  await page.locator("#toc a").nth(3).click();
  assert.equal(await page.locator("#lesson .step:visible").count(), 5);
});

test("the first screen has the size, also of an older guide", async () => {
  const page = await open();
  const widths = () =>
    page
      .locator("#start .bar > span")
      .evaluateAll((parts) => parts.map((part) => Math.round(part.offsetWidth)));
  const [source, tests, other] = await widths();
  assert.ok(source > tests && tests > other && other > 50, `${source}, ${tests}, ${other}`);
  assert.equal(await page.locator("#start .legend > span:visible").count(), 3);
});

test("Copy on a diff gives the code after the change", async () => {
  const page = await open();
  await page.evaluate(() => {
    window.copied = "";
    navigator.clipboard.writeText = async (text) => {
      window.copied = text;
    };
  });
  await toDetailed(page);
  const snippet = page.locator("#matters .snipwrap").first();
  await snippet.locator(".d2h-wrapper").waitFor();
  await snippet.hover();
  await snippet.getByRole("button", { name: "Copy" }).click();
  await snippet.getByRole("button", { name: "Copied" }).waitFor();
  const text = await page.evaluate(() => window.copied);
  assert.match(text, /^ {2}async reissue/);
  assert.match(text, /findForUpdate[^]*status: "reissued"/);
  assert.doesNotMatch(text, /status: "closed"|cards\.find\(|@@|^[+-]/m);
  await snippet.getByRole("button", { name: "Split" }).click();
  await snippet.locator(".d2h-file-side-diff").first().waitFor();
});

test("a box in a diagram opens its links", async () => {
  const page = await open();
  await toDetailed(page);
  const diagram = page.locator("#impact pre.mermaid").first();
  await diagram.locator(".nodeact").waitFor();
  await diagram.locator("g.node", { hasText: "CardRepository" }).click();
  const links = page.getByRole("dialog", { name: "CardRepository" });
  await links.getByRole("link", { name: "Open file" }).waitFor();
  await page.keyboard.press("Escape");
  await links.waitFor({ state: "detached" });
  await diagram.locator(".nodeact").click();
  await links.getByRole("link", { name: "Review" }).click();
  await links.waitFor({ state: "detached" });
  await page.waitForFunction(() => location.hash === "#f-src-card-repository-ts");
  assert.ok(await inWindow(page.locator("#f-src-card-repository-ts")));
});

test("Go to on a question opens the right view, both ways", async () => {
  const page = await open();
  await to(page, "lesson");
  await button(page, "Next").click();
  await ask(page, page.locator(".step:visible li").nth(1), "About the lesson");
  await toDetailed(page);
  await ask(
    page,
    page.locator("#matters .card").nth(1).locator(".pts li").first(),
    "About the lock",
  );
  await button(page, "Questions 2").click();
  const panel = page.getByRole("region", { name: "Questions" });
  await panel.getByRole("button", { name: "Go to" }).nth(0).click();
  await step(page, "Today").waitFor();
  assert.equal(
    await page.evaluate(() => getSelection().toString().trim()),
    "The old card closes last.",
  );
  await panel.getByRole("button", { name: "Go to" }).nth(1).click();
  await page.locator("#matters .card").nth(1).waitFor();
  assert.ok(await inWindow(page.locator("#matters .card").nth(1).locator(".pts li").first()));
  assert.equal(await panel.getByText("Check the place").count(), 0);
});

test("a question stays with its item when the guide changes", async () => {
  const page = await open();
  await toDetailed(page);
  await ask(
    page,
    page.locator("#matters .card").nth(1).locator(".pts li").first(),
    "Why no queue?",
  );
  // A rerun puts a new, more important item before it.
  const text = fs.readFileSync(file, "utf8");
  const card = '<div class="card"><h4><span class="chip high">High</span> Risk: new</h4></div>';
  fs.writeFileSync(
    file,
    text.replace("<summary>What matters</summary>", (all) => all + card),
  );
  await page.locator("#matters h4", { hasText: "Risk: new" }).waitFor();
  await button(page, "Questions 1").click();
  await button(page, "Go to").click();
  await page.waitForFunction(() => location.hash === "#matters-decision-row-lock-not-a-queue");
  assert.equal(await page.getByText("Check the place").count(), 0);
  // The next one takes the item away.
  fs.writeFileSync(
    file,
    fs.readFileSync(file, "utf8").replaceAll("row lock, not a queue", "a queue"),
  );
  await page.locator("#matters h4", { hasText: "Decision: a queue" }).waitFor();
  await button(page, "Questions 1").click();
  await page.getByText("Check the place").waitFor();
  assert.equal((await saved(page)).questions[0].question, "Why no queue?");
});

test("questions from an earlier version are kept and find their item", async () => {
  const page = await open();
  await page.evaluate(() => {
    const old = (section, sectionId, item, anchor, excerpt) => ({
      section,
      excerpt,
      question: `Old, on ${anchor || "a step"}`,
      ref: { item, anchor, section, sectionId },
    });
    const questions = [
      // item-1 was a place, and another item can stand there now.
      old(
        "What matters",
        "matters",
        "Medium Decision: row lock, not a queue",
        "item-1",
        "A second transfer",
      ),
      old("Guide", "", "", "", "A transfer must reach one card."),
      old("What matters", "matters", "High Risk: gone", "item-9", "A text that is gone"),
    ];
    localStorage.setItem(`prg-ask:${location.pathname}`, JSON.stringify(questions));
  });
  await page.reload();
  await button(page, "Questions 3").click();
  const items = page.locator("#askpanel .item");
  assert.deepStrictEqual(
    await items.evaluateAll((all) =>
      all.map((item) => item.innerText.match(/Check the place|not in the guide any more/)?.[0]),
    ),
    [undefined, "Check the place", "not in the guide any more"],
  );
  await items.nth(0).getByRole("button", { name: "Go to" }).click();
  await page.waitForFunction(() => location.hash === "#matters-decision-row-lock-not-a-queue");
  assert.equal((await saved(page)).questions.length, 3);
});

test("a typed question is not lost and each step can be undone", async () => {
  const page = await open();
  await page.keyboard.press("Alt+q");
  await page.getByText("Select some text in the guide first").waitFor();
  await to(page, "lesson");
  await page.locator(".step:visible li").first().selectText();
  await page.keyboard.press("Alt+q");
  const field = page.getByPlaceholder("Your question");
  await field.fill("Half a thought");
  await page.keyboard.press("Escape");
  await field.waitFor({ state: "hidden" });
  await page.reload();
  await page.getByText("Your unfinished question is kept").waitFor();
  await page.keyboard.press("Alt+q");
  assert.equal(await field.inputValue(), "Half a thought");
  await button(page, "Add").click();
  await button(page, "Questions 1").click();
  await button(page, "Edit").click();
  await page.locator("#askpanel textarea").fill("Something else");
  await button(page, "Cancel").click();
  await page.locator("#askpanel").getByText("Half a thought").waitFor();
  assert.ok(await inWindow(page.locator(".walknav button").nth(1)), "the panel leaves Next free");
  await page.evaluate(() => {
    navigator.clipboard.writeText = async (text) => {
      window.copied = text;
    };
  });
  await button(page, "Copy questions").click();
  await button(page, "Copy all again").click();
  assert.match(
    await page.evaluate(() => window.copied),
    /Question: Half a thought\n {2}Page: http/,
  );
});

test("two tabs with one guide lose no question and no typed text", async () => {
  const page = await open();
  await to(page, "lesson");
  await ask(page, page.locator(".step:visible li").first(), "First");
  const other = await lab.page(page.url());
  await button(page, "Questions 1").click();
  await button(page, "Edit").click();
  const field = page.locator("#askpanel textarea");
  await field.fill("First, but better");
  await ask(other, other.locator(".step:visible li").nth(1), "Second");
  await button(page, "Questions 2").waitFor();
  assert.equal(await field.inputValue(), "First, but better");
  await button(page, "Questions 2").click();
  await button(page, "Questions 2").click();
  assert.equal(await field.inputValue(), "First, but better");
  await button(page, "Save").click();
  assert.deepStrictEqual(
    (await saved(page)).questions.map((one) => one.question),
    ["First, but better", "Second"],
  );
  await button(other, "Questions 2").click();
  await other.locator("#askpanel").getByText("First, but better").waitFor();
  await button(other, "Delete").first().click();
  await button(page, "Questions 1").waitFor();
});

test("unfinished text stays with the text it is about", async () => {
  const page = await open();
  await to(page, "lesson");
  await page.locator(".step:visible li").first().selectText();
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill("About the first line");
  await page.keyboard.press("Escape");
  await page.locator(".step:visible li").nth(1).selectText();
  await page.keyboard.press("Alt+q");
  await page.getByText("Add or cancel this question first").waitFor();
  await page
    .locator("#askpop blockquote", { hasText: "A transfer must reach one card." })
    .waitFor();
  assert.equal(await page.getByPlaceholder("Your question").inputValue(), "About the first line");
});

test("the box to ask stays inside the window", async () => {
  const page = await open();
  await toDetailed(page);
  const last = page.locator("#matters .card").nth(1).locator(".pts li").first();
  await last.evaluate((node) => node.scrollIntoView({ block: "end" }));
  await last.selectText();
  await page.keyboard.press("Alt+q");
  assert.ok(await inWindow(button(page, "Add")));
});

test("focus mode follows the contents and ends with the view", async () => {
  const page = await open();
  await toDetailed(page);
  await button(page, "Focus mode").click();
  const bar = page.getByRole("navigation", { name: "Focus mode" });
  await bar.getByText("What matters · Business logic").waitFor();
  await page.keyboard.press("ArrowRight");
  await bar.getByText("What matters · Decision").waitFor();
  await page.locator("#toc a", { hasText: "Why this task" }).click();
  await bar.getByText("Why this task").waitFor();
  assert.equal(await page.locator("main > details.sec:visible").count(), 1);
  await page.goBack();
  await bar.getByText("What matters · Decision").waitFor();
  await to(page, "story");
  await bar.waitFor({ state: "hidden" });
  await step(page, "The case").waitFor();
  await toDetailed(page);
  assert.ok((await page.locator("main > details.sec:visible").count()) > 5);
});

test("print shows everything, light, and leaves the page as it was", async () => {
  const page = await open();
  await to(page, "lesson");
  await page.locator(".step:visible svg").waitFor();
  await page.evaluate(() => {
    window.print = () => {
      window.printed = true;
    };
  });
  await button(page, "Print").click();
  await page.waitForFunction(() => window.printed);
  const paper = async (on) => {
    await page.evaluate(
      (name) => dispatchEvent(new Event(name)),
      on ? "beforeprint" : "afterprint",
    );
    await page.emulateMedia({ media: on ? "print" : "screen" });
  };
  await paper(true);
  const steps = await page.locator(".step").count();
  assert.equal(await page.locator(".step:visible svg:visible").count(), steps);
  assert.equal(
    await page.locator("button:visible, [data-prg-home]:visible, aside:visible").count(),
    0,
  );
  const color = (selector) =>
    page
      .locator(selector)
      .first()
      .evaluate((node) => getComputedStyle(node).fill);
  assert.match(await color(".step g.node rect"), /rgb\(2\d\d, 2\d\d, 2\d\d\)/, "light diagrams");
  await paper(false);
  assert.equal(await page.locator(".step:visible").count(), 1);

  await toDetailed(page);
  await page.locator("#toc a", { hasText: "What matters" }).click();
  await page.locator("#toc a[aria-current]", { hasText: "What matters" }).waitFor();
  await page.locator("#why > summary").click();
  await page.locator("#matters .d2h-wrapper").first().waitFor();
  await paper(true);
  await page.setViewportSize({ width: 718, height: 1000 }); // A4 without its margins.
  assert.ok(await page.locator("#why .card").isVisible());
  assert.ok(await page.locator("#matters details.more li").first().isVisible());
  const cut = await page.evaluate(() =>
    [...document.querySelectorAll("table, pre, .dview, .d2h-code-line")]
      .filter((node) => node.getClientRects().length)
      .filter(
        (node) =>
          node.getBoundingClientRect().right > innerWidth + 1 ||
          (node.tagName === "PRE" && node.scrollWidth > node.clientWidth + 1),
      )
      .map((node) => `${node.tagName} ${node.className}`),
  );
  assert.deepStrictEqual(cut, []);
  const line = await page
    .locator("#matters .d2h-code-line", { hasText: "async reissue" })
    .first()
    .boundingBox();
  assert.ok(line.height < 25, `a line of code is one line on paper, not ${line.height}px`);
  await paper(false);
  assert.equal(await page.locator("#why .card").isVisible(), false);

  await page.setViewportSize({ width: 1280, height: 720 });
  await button(page, "Focus mode").click();
  await paper(true);
  assert.ok(
    (await page.locator("main > details.sec:visible").count()) > 5,
    "all of it in Focus mode",
  );
  await paper(false);
  assert.deepStrictEqual(page.errors, []);
});

test("an older guide says what it does not have", async () => {
  file = lab.guide("guide-api-1.html");
  const text = fs.readFileSync(file, "utf8");
  const older = text
    .replace(
      /<div class="walk" id="(story|technical)">[^]*?<\/div>\s*(?=<div class="walk"|<\/div>)/g,
      "",
    )
    .replace(/<details class="sec" id="rcomments"[^]*?<\/details>/, "");
  fs.writeFileSync(file, older);
  const page = await lab.page(await lab.start(file));
  await page.getByText("Not in this older guide: Story, Technical").waitFor();
  await page.getByText("What it does").waitFor();
  await toDetailed(page);
  await page.getByText("Not in this older guide: Reviewer comments").waitFor();
});

test("a guide opened from disk works, and says what it does not save", async () => {
  file = lab.guide("guide-api-1.html");
  lab.tool("refresh.py", file);
  const page = await lab.page(pathToFileURL(file).href);
  await page
    .getByText("To keep marks, notes and questions, open it from the list of guides")
    .waitFor();
  await to(page, "lesson");
  await page.locator(".step:visible svg").waitFor();
  assert.equal(await page.getByRole("button", { name: /^Mark as read/ }).count(), 0);
  await ask(page, page.locator(".step:visible li").first(), "From disk");
  await toDetailed(page);
  await page.locator("#matters .d2h-wrapper").first().waitFor();
  await page.reload();
  await button(page, "Questions 1").waitFor();
  assert.deepStrictEqual(page.errors, []);
});
