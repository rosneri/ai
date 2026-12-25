// Ask more: select text, write a question, copy the questions for Claude or for the PR.
// A question belongs to an item. It finds its item again after a rerun or a rebuild.
(() => {
  const prg = window.prg;
  if (prg.isCopy) return;
  const { main, all, make, button, say, copy, plain, titleOf, onEscape, putNear, saved } = prg;
  const draftKeeper = prg.keeper(`prg-ask-draft:${prg.page}`);
  const editKeeper = prg.keeper(`prg-ask-edit:${prg.page}`);
  const badge = document.getElementById("askbadge");
  const toggle = document.getElementById("askopen");
  const ITEM = ".card:has(h4), tr[id], .step";

  const isOpen = (question) => !question.closed;
  // A question on the last screen.
  prg.questionRow = (question) => {
    const go = button("Go to", () => goTo(question));
    go.ariaLabel = `Go to: ${question.question.slice(0, 80)}`;
    const about = make("small", { textContent: ` ${where(question)} ` });
    return make("li", {}, question.question, about, go);
  };
  // Text that was typed and not added or saved yet. It survives Escape and a reload.
  let draft = draftKeeper.take()[0] || null;
  let editing = editKeeper.take()[0] || null;
  // Another tab can have added it in the meantime.
  const added = (one) => one.question === draft.text.trim() && one.excerpt === draft.excerpt;
  if (draft?.text && saved.questions().some(added)) draft = null;
  draftKeeper.set(draft);
  editKeeper.set(editing);

  // Where a text stands. Spaces do not count, because a selection and the page differ in them.
  const squash = (text) => text.replace(/\s+/g, "");
  function find(text, box) {
    const wanted = squash(text);
    const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT, (node) =>
      node.parentElement.closest(".codetools, .nodeact, style, pre[hidden]")
        ? NodeFilter.FILTER_REJECT
        : NodeFilter.FILTER_ACCEPT,
    );
    const places = [];
    let letters = "";
    while (walker.nextNode()) {
      const node = walker.currentNode;
      for (let at = 0; at < node.length; at += 1) {
        if (/\s/.test(node.data[at])) continue;
        places.push([node, at]);
        letters += node.data[at];
      }
    }
    const start = wanted ? letters.indexOf(wanted) : -1;
    if (start < 0) return null;
    const range = document.createRange();
    range.setStart(...places[start]);
    const [last, at] = places[start + wanted.length - 1];
    range.setEnd(last, at + 1);
    return range;
  }

  const LEVEL = /^(High|Medium|Low|Info)\s+/;
  const nameOf = (text) =>
    plain(text)
      .replace(LEVEL, "")
      .replace(/^\d+\.\s+/, "")
      .toLowerCase();

  // The item of a question, and whether that is certain.
  function placeOf({ excerpt, ref = {} }) {
    const part = document.getElementById(ref.sectionId || "") || null;
    // Items keep their address when their title changes.
    const own = ref.item && ref.anchor ? document.getElementById(ref.anchor) : null;
    if (own?.matches(ITEM)) return { node: own, sure: true };
    if (ref.item) {
      const name = nameOf(ref.item).slice(0, 80);
      const same = all(ITEM, main).filter((item) => nameOf(titleOf(item)).slice(0, 80) === name);
      const near = part ? same.filter((item) => part.contains(item)) : same;
      const items = near.length ? near : same;
      if (items.length === 1) return { node: items[0], sure: true };
      const holding = items.filter((item) => find(excerpt, item));
      if (holding.length === 1) return { node: holding[0], sure: true };
      if (items.length) return { node: items[0], sure: false };
    } else if (part && find(excerpt, part)) return { node: part, sure: true };
    const holding = all(`${ITEM}, details.sec, #start, h1`, main).filter((item) =>
      find(excerpt, item),
    );
    const smallest = holding.filter(
      (item) => !holding.some((other) => item !== other && item.contains(other)),
    );
    if (smallest.length === 1) return { node: smallest[0], sure: squash(excerpt).length >= 12 };
    return {
      node: smallest[0] || part || main.querySelector(".step, details.sec") || main,
      sure: false,
      gone: !smallest.length,
    };
  }

  // The lines of a file that a selection in a diff covers, and whether they were removed.
  function linesOf(range) {
    const rows = [range.startContainer, range.endContainer].map((node) => {
      const row = (node.nodeType === Node.TEXT_NODE ? node.parentElement : node).closest("tr");
      const side = row?.closest(".d2h-file-side-diff");
      const number = (cell, from = row) =>
        parseInt(from?.querySelector(cell)?.textContent, 10) || 0;
      if (side) {
        // Two columns: before and after. A line that stays has its number after the change there.
        const after = side.nextElementSibling;
        const other = after?.querySelectorAll("tr")[all("tr", side).indexOf(row)];
        const stays = !after || row.querySelector(".d2h-cntx");
        const cell = ".d2h-code-side-linenumber";
        return {
          now: stays ? number(cell, after ? other : row) : 0,
          before: after ? number(cell) : 0,
        };
      }
      return { now: number(".line-num2"), before: number(".line-num1") };
    });
    const now = rows.map((row) => row.now).filter(Boolean);
    const known = now.length ? now : rows.map((row) => row.before).filter(Boolean);
    if (!known.length) return {};
    return { lines: [Math.min(...known), Math.max(...known)], removed: !now.length };
  }

  // The guide's own marks, and links that only name their place. Other links are words of a sentence.
  const extras = (node) =>
    all(".how, .chip, .marks, a[data-at]", node).filter((one) => {
      const [file] = (one.dataset.at || "").split(":");
      const text = plain(one.textContent);
      return !one.dataset.at || text.startsWith(file) || text.startsWith(file.split("/").at(-1));
    });
  // The code that a part names: the link that says so, before one inside a sentence.
  const placeIn = (node) =>
    (node.matches("tr") && node.querySelector(".acts a[data-at]")) || // The row's own place.
    extras(node).find((one) => one.dataset.at) ||
    node.querySelector("a[data-at]");

  function reference(range, inside) {
    const item = inside.closest(ITEM);
    const part = prg.homeOf(item || inside);
    const viewName = part?.id ? part.id[0].toUpperCase() + part.id.slice(1) : "Guide";
    const section = part?.matches("details.sec, #start") ? titleOf(part) : viewName;
    const ref = {
      section,
      sectionId: part?.id || "",
      item: item ? titleOf(item) : "",
      anchor: item?.id || part?.id || "",
    };
    // Which commit the lines are of. After a rerun the same numbers can be other lines.
    if (main.dataset.head) ref.commit = main.dataset.head;
    const code = inside.closest(".snipwrap")?.querySelector("code[data-file]");
    const near = !code && inside.closest("li, p, dd, td");
    const place = near && placeIn(near);
    if (place) ref.place = [place.dataset.at, place.dataset.side || ""];
    if (code) {
      ref.file = code.dataset.file;
      const { lines, removed } = linesOf(range);
      if (lines) ref.lines = lines;
      if (removed) ref.removed = true;
      const link = all("a.file", item || main).find((one) =>
        one.textContent.split(":")[0].endsWith(ref.file),
      );
      const href = link?.getAttribute("href") || "";
      if (href.startsWith("https://github.com/")) {
        ref.code =
          href.replace(/#.*$/, "") +
          (lines && !removed ? `#L${[...new Set(lines)].join("-L")}` : "");
      }
      if (/^[a-z-]+:\/\/file\//.test(href)) {
        ref.editor = href.replace(/:\d+$/, "") + (lines && !removed ? `:${lines[0]}` : "");
      }
    }
    return ref;
  }

  // A question about a whole item, without a selection.
  prg.askAbout = (item) => {
    const heading = item.querySelector("h2, h4") || item.cells?.[0] || item;
    const range = document.createRange();
    range.selectNodeContents(heading);
    const ref = reference(range, heading);
    const at = item.querySelector(".marks").getBoundingClientRect();
    ref.whole = true;
    start({ section: ref.section, excerpt: titleOf(item), ref, at });
  };

  // What a selection says without them, for a reader who has no guide.
  function wordsIn(range, inside, excerpt) {
    let words = excerpt;
    for (const extra of extras(inside.closest(ITEM) || inside)) {
      const more = extra.nextSibling?.textContent.trim() || "";
      const inSentence = extra.matches("a") && /^[\w(]/.test(more);
      if (range.intersectsNode(extra) && !inSentence)
        words = plain(words.replace(plain(extra.textContent), " "));
    }
    return words;
  }

  function selected() {
    const selection = getSelection();
    if (!selection.rangeCount || selection.isCollapsed) return null;
    const excerpt = plain(selection.toString());
    const range = selection.getRangeAt(0).cloneRange();
    if (!range.endOffset) {
      // Three clicks select up to the start of the next part. The question is about this one.
      const walker = document.createTreeWalker(main, NodeFilter.SHOW_TEXT);
      walker.currentNode = range.endContainer;
      while (walker.previousNode() && !walker.currentNode.data.trim());
      if (range.comparePoint(walker.currentNode, 0) >= 0 && walker.currentNode.data)
        range.setEnd(walker.currentNode, walker.currentNode.length);
    }
    const holder = range.commonAncestorContainer;
    const inside = holder.nodeType === Node.TEXT_NODE ? holder.parentElement : holder;
    if (excerpt.length < 3 || !main.contains(inside)) return null;
    const ref = reference(range, inside);
    const words = wordsIn(range, inside, excerpt);
    if (words && words !== excerpt) ref.words = words;
    return { section: ref.section, excerpt, ref, at: [...range.getClientRects()].at(-1) };
  }

  // The questions as text.
  function where({ section, ref = {} }) {
    const lines = ref.lines ? `:${[...new Set(ref.lines)].join("-")}` : "";
    const file = ref.file ? `${ref.file}${lines}${ref.removed ? " (removed lines)" : ""}, ` : "";
    return file + section + (ref.item ? ` > ${ref.item.replace(LEVEL, "")}` : "");
  }
  function pageLink(question) {
    const { node } = placeOf(question);
    const [address] = location.href.split(/[?#]/);
    // The list also has a Markdown view of each guide, for agents.
    const view = location.protocol.startsWith("http") ? "?format=md" : "";
    return address + view + (node.id ? `#${encodeURIComponent(node.id)}` : "");
  }
  function markdown(list) {
    const one = (question) =>
      [
        `- [${where(question)}] "${question.excerpt}"`,
        `Question: ${question.question.replaceAll("\n", "\n  ")}`,
        `Page: ${pageLink(question)}`,
        ...(placeOf(question).sure
          ? []
          : ["Check the place: the guide changed since this question."]),
        ...(question.ref?.code ? [`Code: ${question.ref.code}`] : []),
        ...(question.ref?.editor ? [`Editor: ${question.ref.editor}`] : []),
      ].join("\n  ");
    return `## Questions on ${document.title}\n\n${list.map(one).join("\n")}`;
  }

  // For a comment on the pull request. Its author does not have the guide, so the text stands alone:
  // the lines in the pull request, the words it is about, and the question.
  const { repo = "", pr = "", head = "" } = main.dataset;
  const inPull =
    /^\d+$/.test(pr) && !repo.startsWith("local/") && `https://github.com/${repo}/pull/${pr}`;
  const record = document.getElementById("prg-record");
  const known = record ? JSON.parse(record.textContent) : {};
  // The lines of each file that the pull request page shows. A link to another line would lead nowhere.
  const shownThere = new Map(known.files?.map((file) => [file.path, file.shown]));
  const isThere = (file, lines) =>
    !shownThere.get(file) ||
    lines.every((line) => shownThere.get(file).some(([from, to]) => from <= line && line <= to));
  const changed = new Set(
    record
      ? known.files?.map((file) => file.path)
      : all('code[data-lang="diff"][data-file]', main).map((code) => code.dataset.file),
  );
  // GitHub names a file in a pull request by the hash of its path. Ready before the first click,
  // because a browser lets a page copy only right after one.
  const anchors = new Map();
  if (inPull && crypto.subtle) {
    for (const file of changed) {
      crypto.subtle.digest("SHA-256", new TextEncoder().encode(file)).then((sum) => {
        const hex = [...new Uint8Array(sum)].map((byte) => byte.toString(16).padStart(2, "0"));
        anchors.set(file, `${inPull}/files#diff-${hex.join("")}`);
      });
    }
  }

  const linesAt = (at, side) => {
    const [, file, first, last] = at.match(/^(.+?)(?::(\d+)(?:-(\d+))?)?$/);
    const lines = first ? [Number(first), Number(last || first)] : undefined;
    return { file, lines, removed: side === "old" };
  };

  // The file and the lines a question is about, and their address. A question about an item means the
  // first place that the item names.
  function codeOf(question) {
    const { ref = {}, section } = question;
    const asked = ref.commit || (ref.code || "").match(/\/blob\/([0-9a-f]+)\//)?.[1];
    const commit = asked || head;
    let { file = "", lines, removed = false } = ref;
    let link = "";
    let stale = commit !== head;
    if (!file && ref.place) ({ file, lines, removed } = linesAt(...ref.place));
    if (!file) {
      const { node, sure } = placeOf(question);
      const place = sure && node.matches(ITEM) && placeIn(node);
      if (!place) return { address: "", section };
      ({ file, lines, removed } = linesAt(place.dataset.at, place.dataset.side));
      link = place.href || "";
      stale = false; // The item stands in this guide, with its place of now.
    }
    if (ref.file && !asked) lines = undefined; // From an old version: nobody knows of which commit.
    const path = file.split("/").map(encodeURIComponent).join("/");
    const rows = lines ? `#${[...new Set(lines)].map((line) => `L${line}`).join("-")}` : "";
    const blob =
      inPull && !removed ? `https://github.com/${repo}/blob/${commit}/${path}${rows}` : "";
    // Asked about an earlier commit. There the lines are still the same.
    if (stale && !removed) return { file, lines, address: blob || ref.code || "" };
    if (stale) lines = undefined; // Nobody can tell where removed lines stand now.
    const side = removed ? "L" : "R";
    const ends = lines ? [...new Set(lines)].map((line) => side + line).join("-") : "";
    if (lines && !removed && blob && !isThere(file, lines)) {
      return { file, lines, address: blob };
    }
    const own = anchors.get(file);
    return { file, lines, removed, address: own ? own + ends : link || ref.code || blob };
  }

  // A name with an @ in front would tell that person about the comment.
  const quiet = (text) => text.replace(/(^|[^\w`])@(?=[\w-])/g, "$1@\u200b");
  // Words of the page are not Markdown. Without this, <string> would vanish and __init__ be bold.
  const literal = (text) =>
    quiet(text)
      .replace(/[\\`*[\]<>~|]|(?<![^\W_])_|_(?![^\W_])/g, "\\$&")
      .replace(/&(?=#|\w+;)/g, "&amp;");
  // A path in the user's copy means nothing to anybody else, and it can hold a name.
  const folder = known.folder?.length > 1 ? known.folder : "";
  const [home] = folder.match(/^\/(?:Users|home)\/[^/]+/) || [];
  const atHome = (text) => {
    if (folder) text = text.replaceAll(`${folder}/`, "").replaceAll(folder, "the repository");
    return home ? text.replaceAll(home, "~") : text;
  };
  function inCode(text) {
    const longest = Math.max(0, ...(text.match(/`+/g) || []).map((run) => run.length));
    const fence = "`".repeat(longest + 1);
    const space = /^`|`$/.test(text) ? " " : "";
    return fence + space + text + space + fence;
  }
  function comment(question) {
    const { file, lines, removed, address } = codeOf(question);
    const at = lines ? [...new Set(lines)] : [];
    const place =
      file &&
      inCode(file) +
        (at.length ? ` ${at.length > 1 ? "lines" : "line"} ${at.join(" to ")}` : "") +
        (removed ? ", before this change" : "");
    const { file: isCode, own, whole } = question.ref || {};
    const words = atHome(question.ref?.words || question.excerpt);
    const short = words.length > 300 ? `${words.slice(0, 300)}…` : words;
    const name = short.replace(LEVEL, "").replace(/^\d+\.\s+/, "");
    const excerpt = isCode ? inCode(short) : literal(short);
    // The guide's own question can hold a name or a tag. What stands between ` is safe already.
    const asked = own
      ? question.question
          .split(/(`+[^`]+`+)/)
          .map((part, at) => (at % 2 ? part : literal(part)))
          .join("")
      : question.question;
    return [
      place && (address ? `[${place}](${address})` : place),
      // The name of an item is the guide's, so it does not stand there as if somebody wrote it.
      own || (whole && name === file) ? "" : whole ? `About: ${literal(name)}` : `> ${excerpt}`,
      atHome(asked),
    ]
      .filter(Boolean)
      .join("\n\n");
  }
  const comments = (list) =>
    list.length === 1
      ? comment(list[0])
      : list
          .map((one, at) => `${at + 1}. ${comment(one).replace(/\n(?=.)/g, "\n   ")}`)
          .join("\n\n");

  // A question that the guide would ask can become the reader's own.
  const wordsOf = (item) => {
    const copyOfItem = item.cloneNode(true);
    for (const extra of extras(copyOfItem)) {
      const inSentence = extra.matches("a") && /^[\w(]/.test(extra.nextSibling?.textContent.trim());
      if (inSentence) extra.replaceWith(inCode(plain(extra.textContent)));
      else extra.remove();
    }
    all("code", copyOfItem).forEach((code) => code.replaceWith(inCode(code.textContent)));
    return plain(copyOfItem.textContent);
  };
  prg.takeOver = (item) => {
    const words = wordsOf(item);
    const has = () => saved.questions().some((one) => one.ref?.own && one.question === words);
    const take = button("Add to my questions", () => {
      const part = prg.homeOf(item);
      const ref = { ...reference(document.createRange(), item), own: true };
      const place = placeIn(item)?.dataset;
      if (place) {
        const { file, lines, removed } = linesAt(place.at, place.side);
        Object.assign(ref, { file, removed });
        if (lines) ref.lines = lines;
      }
      const id = newId();
      const excerpt = plain(item.textContent).slice(0, 3000);
      saved.change({
        do: "ask",
        question: { id, section: titleOf(part), excerpt, question: words, ref },
      });
      say(`Question added. ${saved.questions().filter(isOpen).length} open.`, { seen: true });
    });
    take.ariaLabel = `Add to my questions: ${words.slice(0, 80)}`;
    return has() ? make("small", { textContent: "In your questions" }) : take;
  };

  // The box to write in.
  const newId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
  const tip = button("Ask more", () => start(offered), {
    className: "ask-ui",
    id: "askbtn",
    hidden: true,
  });
  let offered = null;
  tip.onmousedown = (event) => event.preventDefault(); // Keeps the selection.
  const box = make("div", { className: "ask-ui", id: "askpop", role: "dialog", hidden: true });
  const panel = make("section", { className: "ask-ui", id: "askpanel", hidden: true });
  box.ariaLabel = "Ask more";
  panel.ariaLabel = "Questions";
  document.body.append(tip, box, panel);

  function show() {
    badge.textContent = saved.questions().filter(isOpen).length;
    if (!panel.hidden) list();
  }

  const update = (ids, values) => {
    for (const id of ids) saved.change({ do: "ask", question: { id, ...values } });
  };

  function keepDraft(next) {
    draft = next;
    draftKeeper.set(draft);
  }
  function keepEdit(next) {
    editing = next;
    editKeeper.set(editing);
  }

  function write(place) {
    const { section, excerpt, ref } = place;
    tip.hidden = true;
    if (!box.contains(document.activeElement)) from = document.activeElement;
    const text = make("textarea", { placeholder: "Your question", value: draft?.text || "" });
    text.ariaLabel = "Your question";
    text.oninput = () => {
      keepDraft(text.value.trim() ? { section, excerpt, ref, text: text.value } : null);
    };
    const add = () => {
      if (!text.value.trim()) {
        text.focus();
        return;
      }
      const added = { id: newId(), section, excerpt, question: text.value.trim(), ref };
      done();
      getSelection().removeAllRanges();
      saved.change({ do: "ask", question: added });
      say(`Question added. ${saved.questions().filter(isOpen).length} open.`, { seen: true });
    };
    text.onkeydown = (event) => {
      if (event.key !== "Enter" || !(event.metaKey || event.ctrlKey)) return;
      event.preventDefault(); // In Firefox the same key would press the button that gets the focus.
      add();
    };
    box.replaceChildren(
      make("b", { textContent: `Ask more · ${where(place)}` }),
      make("blockquote", { textContent: excerpt }),
      text,
      make("div", { className: "row" }, button("Add", add), button("Cancel", done)),
    );
    box.hidden = false;
    putNear(box, place.at || toggle.getBoundingClientRect());
    text.focus();
  }

  // One question at a time: unfinished text stays with the text it is about.
  function start(place) {
    if (!draft || (place.excerpt === draft.excerpt && place.ref.anchor === draft.ref?.anchor)) {
      write(place);
      return;
    }
    resume();
    say("Add or cancel this question first.", { seen: true });
  }

  function resume() {
    panel.hidden = true;
    goTo(draft);
    write({ ...draft, at: selected()?.at });
  }

  let from = null; // The button that asked. The focus goes back to it.
  function closeBox() {
    box.hidden = true;
    if (from?.isConnected && from !== document.body) from.focus({ preventScroll: true });
    from = null;
  }
  function done() {
    keepDraft(null);
    closeBox();
  }

  onEscape(() => {
    if (panel.hidden) return false;
    panel.hidden = true;
    toggle.focus();
    return true;
  });
  onEscape(() => {
    if (box.hidden) return false;
    closeBox();
    if (draft) say("Your text is kept. Press Alt+Q to go on with it.", { seen: true });
    return true;
  });

  // The questions so far.
  function goTo(question) {
    const { node } = placeOf(question);
    prg.go(node, { block: "center", flash: true, focus: true });
    const range = find(question.excerpt, node);
    if (!range) return;
    for (let up = range.startContainer.parentElement; up && up !== node; up = up.parentElement) {
      if (up.tagName === "DETAILS") up.open = true;
    }
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    (range.startContainer.parentElement || node).scrollIntoView({ block: "center" });
  }

  // Copies questions for Claude, or for a comment on the pull request.
  async function copyThese(these, on, toPull = false) {
    if (!(await copy(toPull ? comments(these) : markdown(these), on))) return;
    const ids = these.map((question) => question.id);
    // The button shows "Copied" for a moment before the list is drawn again.
    setTimeout(() => update(ids, toPull ? { commented: true } : { copied: true }), 1200);
  }

  // The field to change a question. What is typed stays when the list is drawn again.
  function editor(question) {
    const field = make("textarea", { value: editing.text });
    field.ariaLabel = "Your question";
    field.oninput = () => keepEdit({ id: question.id, text: field.value });
    const end = () => {
      keepEdit(null);
      list();
    };
    const save = () => {
      const text = field.value.trim();
      const changed = text && text !== question.question;
      end();
      if (changed) update([question.id], { question: text, copied: false, commented: false });
    };
    return [field, make("div", { className: "row" }, button("Save", save), button("Cancel", end))];
  }

  function controls(question) {
    const { address } = codeOf(question);
    const link = address || question.ref?.code || question.ref?.editor;
    const words = address.includes("/files#diff-") ? "Open in the PR" : "Open the code";
    return make(
      "div",
      { className: "row" },
      button("Go to", () => goTo(question)),
      link ? make("a", { className: "btn", href: link, textContent: words }) : null,
      button("Copy for Claude", (event) => copyThese([question], event.currentTarget)),
      button("Copy for the PR", (event) => copyThese([question], event.currentTarget, true)),
      button("Edit", () => {
        keepEdit({ id: question.id, text: question.question });
        list();
        panel.querySelector("textarea").focus();
      }),
      button(question.closed ? "Open again" : "Close question", () =>
        update([question.id], { closed: !question.closed }),
      ),
      button("Delete", () => saved.change({ do: "delete", id: question.id })),
    );
  }

  function copiedFor({ copied, commented }) {
    const names = [copied && "for Claude", commented && "for the PR"].filter(Boolean);
    if (!names.length) return null;
    return make("div", { className: "copied-tag", textContent: `Copied ${names.join(" and ")}` });
  }

  function item(question) {
    const { sure, gone } = placeOf(question);
    const unsure = gone
      ? "What this is about is not in the guide any more."
      : "Check the place: the guide changed.";
    return make(
      "div",
      { className: "item" },
      make("div", { className: "sec", textContent: where(question) }),
      sure ? null : make("div", { className: "unsure", textContent: unsure }),
      question.ref?.own ? null : make("blockquote", { textContent: question.excerpt }),
      ...(editing?.id === question.id
        ? editor(question)
        : [make("p", { className: "asked", textContent: question.question }), controls(question)]),
      copiedFor(question),
    );
  }

  function list() {
    const typing = panel.contains(document.activeElement) ? document.activeElement : null;
    const caret = typing?.selectionStart;
    const questions = saved.questions();
    const open = questions.filter(isOpen);
    const closed = questions.filter((question) => question.closed);
    const close = button("Close", () => {
      panel.hidden = true;
      toggle.focus();
    });
    // Those that were not copied there yet. When all were, all of them again.
    const copyAll = (name, kind) => {
      const left = open.filter((question) => !question[kind]);
      const these = left.length ? left : open;
      const which = left.length && left.length < open.length ? `${left.length} new` : "all";
      return button(
        `Copy ${which} ${name}`,
        (event) => copyThese(these, event.currentTarget, kind === "commented"),
        { disabled: !open.length },
      );
    };
    panel.replaceChildren(
      make("b", { textContent: `Open questions (${open.length})` }),
      draft && box.hidden
        ? make(
            "div",
            { className: "item" },
            make("div", { className: "sec", textContent: `Not added yet: ${where(draft)}` }),
            make("p", { className: "asked", textContent: draft.text }),
            make("div", { className: "row" }, button("Go on writing", resume)),
          )
        : "",
      ...(questions.length || draft
        ? open.map(item)
        : [
            make("p", {
              className: "note",
              textContent:
                "Select text in the guide, then Ask more or Alt+Q. Or press Ask on an item.",
            }),
          ]),
      closed.length
        ? make(
            "details",
            { className: "more", open: panel.querySelector("details")?.open || false },
            make("summary", { textContent: `Closed (${closed.length})` }),
            ...closed.map(item),
          )
        : "",
      make(
        "div",
        { className: "row foot" },
        copyAll("for Claude", "copied"),
        copyAll("for the PR", "commented"),
        close,
      ),
    );
    if (typing?.matches("textarea")) {
      const field = panel.querySelector("textarea");
      field?.focus();
      field?.setSelectionRange(caret, caret);
    }
  }

  toggle.onclick = () => {
    panel.hidden = !panel.hidden;
    if (!panel.hidden) list();
  };

  // The button next to a selection.
  function offer() {
    if (!box.hidden) return;
    offered = selected();
    tip.hidden = !offered;
    if (offered) putNear(tip, offered.at);
  }
  document.addEventListener("mouseup", () => setTimeout(offer));
  document.addEventListener("touchend", () => setTimeout(offer, 300));
  document.addEventListener("keyup", (event) => {
    if (event.key === "Shift" || event.key.startsWith("Arrow")) offer();
  });
  document.addEventListener("selectionchange", () => {
    if (box.hidden && !selected()) tip.hidden = true;
  });
  document.addEventListener("keydown", (event) => {
    if (!event.altKey || event.code !== "KeyQ") return;
    event.preventDefault();
    if (!box.hidden) return;
    const place = selected();
    if (place) start(place);
    else if (draft) resume();
    else {
      const item = event.target.closest?.(ITEM);
      if (item && main.contains(item)) prg.askAbout(item);
      else say("Select some text in the guide first, or press Ask on an item.", { seen: true });
    }
  });

  document.addEventListener("prg-saved", show);
  show();
  if (draft) say("Your unfinished question is kept. Press Alt+Q to go on with it.", { seen: true });
})();
