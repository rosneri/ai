// Ask more: select text, write a question, copy the questions for Claude or for the PR.
// A question belongs to an item. It finds its item again after a rerun or a rebuild.
(() => {
  const prg = window.prg;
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
    const code = inside.closest(".snipwrap")?.querySelector("code[data-file]");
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
    start({ section: ref.section, excerpt: titleOf(item), ref, at });
  };

  function selected() {
    const selection = getSelection();
    if (!selection.rangeCount || selection.isCollapsed) return null;
    const excerpt = plain(selection.toString());
    const range = selection.getRangeAt(0);
    const holder = range.commonAncestorContainer;
    const inside = holder.nodeType === Node.TEXT_NODE ? holder.parentElement : holder;
    if (excerpt.length < 3 || !main.contains(inside)) return null;
    const ref = reference(range, inside);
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

  // The box to write in.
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
      const id = `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
      const added = { id, section, excerpt, question: text.value.trim(), ref };
      done();
      getSelection().removeAllRanges();
      saved.change({ do: "ask", question: added });
      say(`Question added. ${saved.questions().filter(isOpen).length} open.`, { seen: true });
    };
    text.onkeydown = (event) => {
      if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) add();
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

  async function copyThese(these, on) {
    if (!(await copy(markdown(these), on))) return;
    const ids = these.map((question) => question.id);
    // The button shows "Copied" for a moment before the list is drawn again.
    setTimeout(() => update(ids, { copied: true }), 1200);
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
      if (changed) update([question.id], { question: text, copied: false });
    };
    return [field, make("div", { className: "row" }, button("Save", save), button("Cancel", end))];
  }

  function controls(question) {
    const link = question.ref?.code || question.ref?.editor;
    return make(
      "div",
      { className: "row" },
      button("Go to", () => goTo(question)),
      link ? make("a", { className: "btn", href: link, textContent: "Open the code" }) : null,
      button("Copy", (event) => copyThese([question], event.currentTarget)),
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
      make("blockquote", { textContent: question.excerpt }),
      ...(editing?.id === question.id
        ? editor(question)
        : [make("p", { className: "asked", textContent: question.question }), controls(question)]),
      question.copied ? make("div", { className: "copied-tag", textContent: "Copied" }) : null,
    );
  }

  function list() {
    const typing = panel.contains(document.activeElement) ? document.activeElement : null;
    const caret = typing?.selectionStart;
    const questions = saved.questions();
    const open = questions.filter(isOpen);
    const closed = questions.filter((question) => question.closed);
    const left = open.filter((question) => !question.copied);
    const close = button("Close", () => {
      panel.hidden = true;
      toggle.focus();
    });
    const copyNew = button("Copy questions", (event) => copyThese(left, event.currentTarget), {
      title: "Copy the questions that are not copied yet",
      disabled: !left.length,
    });
    const copyAll = button("Copy all again", (event) => copyThese(open, event.currentTarget), {
      hidden: !open.some((question) => question.copied),
    });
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
      make("div", { className: "row foot" }, copyNew, copyAll, close),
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
