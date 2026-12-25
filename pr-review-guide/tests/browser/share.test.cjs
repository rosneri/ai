// A copy to send, and questions for a comment on the pull request.
const assert = require("node:assert");
const { createHash } = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const { after, afterEach, before, test } = require("node:test");
const { Lab } = require("./lab.cjs");

let lab;
let file;
before(async () => {
  lab = await Lab.open();
  file = path.join(lab.guides, "guide-api-7.html");
  fs.copyFileSync(path.join(lab.versions(), "first.html"), file);
  // GitHub answers that everybody can see acme/api, until a test says otherwise.
  lab.public = path.join(lab.home, "public");
  fs.writeFileSync(lab.public, "");
  const gh = path.join(lab.home, "bin", "gh");
  fs.mkdirSync(path.dirname(gh));
  const answer = `test -e "${lab.public}" && echo '{"private": false, "visibility": "public"}' && exit\necho '{"private": true, "visibility": "private"}'`;
  fs.writeFileSync(gh, `#!/bin/sh\n${answer}\n`, { mode: 0o755 });
  process.env.PATH = `${path.dirname(gh)}:${process.env.PATH}`;
});
afterEach(async () => {
  for (const page of lab.context.pages()) await page.close();
  await lab.stop();
  await lab.fresh();
});
after(() => lab.close());

const button = (page, name) => page.getByRole("button", { name, exact: true });
const to = (page, view) => page.locator(`#views a[data-view=${view}]`).click();
async function open() {
  const page = await lab.page(await lab.start(file));
  await page.evaluate(() => {
    navigator.clipboard.writeText = async (text) => {
      window.copied = text;
    };
  });
  return page;
}
const copied = (page) => page.evaluate(() => window.copied);
async function ask(page, text, question) {
  await text.selectText();
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill(question);
  await button(page, "Add").click();
}

test("a copy opens alone, with its diagrams and code, and without what only the reader needs", async () => {
  let page = await open();
  await to(page, "lesson");
  await ask(page, page.locator(".step:visible li").first(), "My own secret question");
  await button(page, "Copy to send").click();
  await page.getByText("Everybody can see this pull request.").waitFor();
  const waiting = page.waitForEvent("download");
  await page.getByRole("link", { name: "Download the copy" }).click();
  const download = await waiting;
  assert.equal(download.suggestedFilename(), "review-guide-api-7.html");
  await page.locator("#sendbox").waitFor({ state: "hidden" });
  const alone = fs.mkdtempSync(path.join(lab.home, "sent-"));
  const sent = path.join(alone, "guide.html");
  await download.saveAs(sent);
  await lab.stop();

  page = await lab.page(`file://${sent}`);
  await page.getByText("This is a copy of a guide").waitFor();
  assert.ok(!fs.readFileSync(sent, "utf8").includes("My own secret question"));
  await to(page, "lesson");
  await page.locator(".step:visible svg").first().waitFor();
  await to(page, "detailed");
  await page.locator("#matters .d2h-wrapper").first().waitFor();
  for (const name of ["Ask", "Mark as read", "Copy to send", /^Questions/, "Close this risk"]) {
    assert.equal(await page.getByRole("button", { name }).filter({ visible: true }).count(), 0);
  }
  await page.locator("#matters h4").first().selectText();
  await page.keyboard.press("Alt+q");
  await to(page, "end");
  await page.getByText("The risks, files and questions of this guide.").waitFor();
  await page.locator("#end").getByText("How long can the lock last?").waitFor();
  assert.equal(await page.locator("textarea").count(), 0);
  assert.deepEqual(page.errors, []);
  assert.deepEqual(lab.outside, []);
});

test("a private pull request asks before the copy", async () => {
  fs.rmSync(lab.public);
  const page = await open();
  await button(page, "Copy to send").click();
  await page.getByText("acme/api is private.").waitFor();
  await page.getByRole("link", { name: "Download it anyway" }).waitFor();
  await page.keyboard.press("Escape");
  await page.locator("#sendbox").waitFor({ state: "hidden" });
  fs.writeFileSync(lab.public, "");
  assert.deepEqual(page.errors, []);
});

test("a question becomes a comment with the lines in the pull request", async () => {
  const page = await open();
  await to(page, "detailed");
  const line = page.locator("#matters .d2h-code-line-ctn", { hasText: "findForUpdate" }).first();
  await ask(page, line, "Does this wait for ever?");
  await button(page, "Questions 1").click();
  const hash = createHash("sha256").update("src/card.repository.ts").digest("hex");
  const address = `https://github.com/acme/api/pull/7/files#diff-${hash}R9`;
  const link = page.locator("#askpanel").getByRole("link", { name: "Open in the PR" });
  assert.equal(await link.getAttribute("href"), address);
  await button(page, "Copy for the PR").click();
  const text = await copied(page);
  assert.equal(
    text,
    `[\`src/card.repository.ts\` line 9](${address})\n\n> \`const card = await this.db.cards.findForUpdate(cardId);\`\n\nDoes this wait for ever?`,
  );
  await page.locator("#askpanel").getByText("Copied for the PR").waitFor();
  assert.deepEqual(page.errors, []);
});

test("a question of the guide joins the list, and all go into one comment", async () => {
  const page = await open();
  await to(page, "end");
  await page.getByRole("button", { name: /^Add to my questions/ }).click();
  await page.locator("#end").getByText("In your questions").waitFor();
  await to(page, "detailed");
  await page
    .locator("#matters-lock")
    .getByRole("button", { name: /^Ask about/ })
    .click();
  await page.getByPlaceholder("Your question").fill("Why here?\nAnd why now?");
  await button(page, "Add").click();
  await button(page, "Questions 2").click();
  await button(page, "Copy all for the PR").click();
  const text = await copied(page);
  assert.match(
    text,
    /^1\. How long can the lock last\?\n\n2\. \[`src\/card\.repository\.ts` line 9\]/,
  );
  assert.match(text, /\n {3}Why here\?\n {3}And why now\?$/);
  assert.ok(!text.includes("127.0.0.1"));
  await page.reload();
  await button(page, "Questions 2").click();
  assert.equal(await page.locator("#askpanel .unsure").count(), 0);
  assert.deepEqual(page.errors, []);
});

test("words of the page are safe in a comment, with the place that they name", async () => {
  const page = await open();
  await to(page, "detailed");
  const item = page.locator("#matters-lock");
  // As a writer could have put it: a claim with its own mark and its own place.
  await item.evaluate((node) => {
    const line = document.createElement("li");
    line.innerHTML =
      '<span class="how">Seen in the code</span> A Map&lt;string, Card&gt; calls __init__ for @dana, not <a class="file" data-at="src/card.repository.ts:9">reissue</a>. ' +
      '<a class="file" data-at="src/transfer.service.ts:6-7">transfer.service.ts:6-7</a>';
    node.querySelector("ul").append(line);
  });
  const line = item.locator("li", { hasText: "Map<string" });
  await ask(page, line, "Generics?");
  await button(page, "Questions 1").click();
  await button(page, "Copy for the PR").click();
  const text = await copied(page);
  assert.match(text, /^\[`src\/transfer\.service\.ts` lines 6 to 7\]\(/);
  assert.ok(
    text.includes(
      "\n\n> A Map\\<string, Card\\> calls \\_\\_init\\_\\_ for @\u200bdana, not reissue.\n\nGenerics?",
    ),
    text,
  );
  assert.deepEqual(page.errors, []);
});

test("three clicks on a line ask about that line, and paths of this computer stay here", async () => {
  const page = await open();
  await to(page, "detailed");
  const list = page.locator("#matters-lock ul").first();
  await list.evaluate((node) => {
    const line = document.createElement("li");
    line.innerHTML =
      'Read it in /home/me/notes. <a class="file" data-at="src/transfer.service.ts:7">src/transfer.service.ts:7</a>';
    node.prepend(line);
    const { folder } = JSON.parse(document.getElementById("prg-record").textContent);
    node.children[1].append(` In ${folder}/src/a.ts.`);
  });
  await list
    .locator("li")
    .first()
    .click({ clickCount: 3, position: { x: 60, y: 8 } });
  await page.keyboard.press("Alt+q");
  await page.getByPlaceholder("Your question").fill("Here?");
  await button(page, "Add").click();
  await button(page, "Questions 1").click();
  await button(page, "Copy for the PR").click();
  assert.match(await copied(page), /^\[`src\/transfer\.service\.ts` line 7\]/);
  await page.locator("#askopen").click();
  await ask(page, list.locator("li").nth(1), "And there?");
  await button(page, "Questions 2").click();
  await button(page, "Copy all for the PR").click();
  assert.match(await copied(page), / In src\/a\.ts\./);
  assert.deepEqual(page.errors, []);
});

test("a row of the table, and a line that the pull request does not show", async () => {
  const page = await open();
  await to(page, "detailed");
  const row = page.locator("#impact tr[id]", { hasText: "CardRepository.close" });
  await row.getByRole("button", { name: "Ask about: CardRepository.close" }).click();
  await page.getByPlaceholder("Your question").fill("Who calls it?");
  await button(page, "Add").click();
  // As when the change ends further up in the file.
  const text = fs.readFileSync(file, "utf8").replace(/"shown": ?\[\[.*?\]\]/g, '"shown":[[1,3]]');
  await button(page, "Questions 1").click();
  await button(page, "Copy for the PR").click();
  assert.match(
    await copied(page),
    /^\[`src\/card\.repository\.ts` line 14\]\(https:\/\/github\.com\/acme\/api\/pull\/7\/files#diff-\w+R14\)\n\nAbout: CardRepository\.close\n\nWho calls it\?$/,
  );
  fs.writeFileSync(file, text);
  await page.reload();
  await button(page, "Questions 1").click();
  const link = page.locator("#askpanel").getByRole("link", { name: "Open the code" });
  assert.match(await link.getAttribute("href"), /\/blob\/\w+\/src\/card\.repository\.ts#L14$/);
  assert.deepEqual(page.errors, []);
});

test("a question from an earlier commit keeps the lines of that commit", async () => {
  const page = await open();
  await to(page, "detailed");
  const line = page.locator("#matters .d2h-code-line-ctn", { hasText: "findForUpdate" }).first();
  await ask(page, line, "Does this wait for ever?");
  const old = await page.locator("main").getAttribute("data-head");
  const text = fs.readFileSync(file, "utf8").replace(`data-head="${old}"`, 'data-head="f00d"');
  fs.writeFileSync(file, text);
  await page.reload();
  await button(page, "Questions 1").click();
  const link = page.locator("#askpanel").getByRole("link", { name: "Open the code" });
  assert.equal(
    await link.getAttribute("href"),
    `https://github.com/acme/api/blob/${old}/src/card.repository.ts#L9`,
  );
  assert.deepEqual(page.errors, []);
});

test("the sample of the README opens from a clone", async () => {
  const page = await lab.page(`file://${path.join(__dirname, "..", "..", "sample", "guide.html")}`);
  await page.getByText("This is a copy of a guide").waitFor();
  await to(page, "lesson");
  await page.locator(".step:visible svg").first().waitFor();
  await to(page, "detailed");
  await page.locator("#matters .d2h-wrapper").first().waitFor();
  assert.deepEqual(page.errors, []);
  assert.deepEqual(lab.outside, []);
});
