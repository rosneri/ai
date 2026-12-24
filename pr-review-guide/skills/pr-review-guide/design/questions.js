// Ask more: select text, write a question, copy the questions for Claude or for the PR.
// A question belongs to an item. It finds its item again after a rerun or a rebuild.
(() => {
  const prg = window.prg;
  const { main, all, make, button, store, say, copy, plain, titleOf, onEscape, putNear } = prg;
  const KEY = `prg-ask:${prg.page}`;
  const DRAFT = `prg-ask-draft:${prg.page}`;
  const badge = document.getElementById("askbadge");
  const toggle = document.getElementById("askopen");
  const ITEM = ".card:has(h4), tr[id], .step";

  function read(key, otherwise) {
    try {
      return JSON.parse(store.get(key)) || otherwise;
    } catch {
      return otherwise;
    }
  }
  const readAll = () => {
    const saved = read(KEY, []);
    return Array.isArray(saved) ? saved : [];
  };
  let questions = readAll();
  let draft = read(DRAFT, null);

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
    const holding = all(`${ITEM}, details.sec, h1`, main).filter((item) => find(excerpt, item));
    const smallest = holding.filter(
      (item) => !holding.some((other) => item !== other && item.contains(other)),
    );
    if (smallest.length === 1) return { node: smallest[0], sure: squash(excerpt).length >= 12 };
    return {
      node: smallest[0] || part || main.querySelector(".step, details.sec") || main,
      sure: false,
    };
  }

  // The lines of a file that a selection in a diff covers.
  function linesOf(range) {
    const numbers = [range.startContainer, range.endContainer].map((node) => {
      const row = (node.nodeType === Node.TEXT_NODE ? node.parentElement : node).closest("tr");
      const cells = row ? all(".line-num2, .line-num1, .d2h-code-side-linenumber", row) : [];
      return cells.map((cell) => parseInt(cell.textContent, 10)).find(Boolean);
    });
    const known = numbers.filter(Boolean);
    return known.length ? [Math.min(...known), Math.max(...known)] : null;
  }

  function reference(range, inside) {
    const part = inside.closest(".walk, details.sec");
    const item = inside.closest(ITEM);
    const viewName = prg.view()[0].toUpperCase() + prg.view().slice(1);
    const section = part?.matches("details.sec") ? titleOf(part) : part ? viewName : "Guide";
    const ref = {
      section,
      sectionId: part?.id || "",
      item: item ? titleOf(item) : "",
      anchor: item?.id || part?.id || "",
    };
    const code = inside.closest(".snipwrap")?.querySelector("code[data-file]");
    if (code) {
      ref.file = code.dataset.file;
      const lines = linesOf(range);
      if (lines) ref.lines = lines;
      const link = all("a.file", item || main).find((one) =>
        one.textContent.split(":")[0].endsWith(ref.file),
      );
      const href = link?.getAttribute("href") || "";
      if (/^[a-z-]+:\/\/file\//.test(href)) {
        ref.editor = href.replace(/:\d+$/, "") + (lines ? `:${lines[0]}` : "");
      }
    }
    return ref;
  }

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
    const file = ref.file ? `${ref.file}${lines}, ` : "";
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
        ...(question.ref?.editor ? [`Editor: ${question.ref.editor}`] : []),
      ].join("\n  ");
    return `## Questions on ${document.title}\n\n${list.map(one).join("\n")}`;
  }

  // The box to write in.
  const tip = button("Ask more", () => write(offered), {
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

  function keep() {
    const saved = store.set(KEY, JSON.stringify(questions));
    badge.textContent = questions.length;
    if (!saved) {
      say("This browser does not save questions for this page. Copy them before you close it.", {
        seen: true,
      });
    }
    if (!panel.hidden) list();
  }

  // A question that was typed and not added yet. It survives Escape and a reload.
  function keepDraft(next) {
    draft = next;
    store.set(DRAFT, JSON.stringify(draft));
  }

  function write(place) {
    const { section, excerpt, ref } = place;
    tip.hidden = true;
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
      questions = [...readAll(), { section, excerpt, question: text.value.trim(), ref }];
      done();
      getSelection().removeAllRanges();
      keep();
      say(`Question added. ${questions.length} in total.`, { seen: true });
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

  function resume() {
    panel.hidden = true;
    goTo(draft);
    write({ ...draft, at: selected()?.at });
  }

  function done() {
    keepDraft(null);
    box.hidden = true;
  }

  onEscape(() => {
    if (panel.hidden || panel.querySelector("textarea")) return false;
    panel.hidden = true;
    toggle.focus();
    return true;
  });
  onEscape(() => {
    if (box.hidden) return false;
    box.hidden = true;
    if (draft) say("Your text is kept. Press Alt+Q to go on with it.", { seen: true });
    return true;
  });

  // The questions so far.
  function goTo(question) {
    const { node } = placeOf(question);
    prg.go(node, { block: "center", flash: true });
    const range = find(question.excerpt, node);
    if (!range) return;
    for (let up = range.startContainer.parentElement; up && up !== node; up = up.parentElement) {
      if (up.tagName === "DETAILS") up.open = true;
    }
    getSelection().removeAllRanges();
    getSelection().addRange(range);
    (range.startContainer.parentElement || node).scrollIntoView({ block: "center" });
  }

  function change(question, values) {
    Object.assign(question, values);
    keep();
  }

  async function copyThese(these, on) {
    if (!(await copy(markdown(these), on))) return;
    for (const question of these) question.copied = true;
    // The button shows "Copied" for a moment before the list is drawn again.
    setTimeout(keep, 1200);
  }

  function item(question) {
    const { sure } = placeOf(question);
    const text = make("p", { className: "asked", textContent: question.question });
    const row = make("div", { className: "row" });
    const editor = question.ref?.editor;
    row.append(
      button("Go to", () => goTo(question)),
      ...(editor
        ? [make("a", { className: "btn", href: editor, textContent: "Open in editor" })]
        : []),
      button("Copy", (event) => copyThese([question], event.currentTarget)),
      button("Edit", () => {
        const field = make("textarea", { value: question.question });
        field.ariaLabel = "Your question";
        text.replaceWith(field);
        const save = button("Save", () => {
          const next = field.value.trim();
          field.remove();
          if (next && next !== question.question)
            change(question, { question: next, copied: false });
          else list();
        });
        row.replaceChildren(save, button("Cancel", list));
        field.focus();
      }),
      button("Delete", () => {
        questions = questions.filter((other) => other !== question);
        keep();
      }),
    );
    return make(
      "div",
      { className: "item" },
      make("div", { className: "sec", textContent: where(question) }),
      sure
        ? null
        : make("div", { className: "unsure", textContent: "Check the place: the guide changed." }),
      make("blockquote", { textContent: question.excerpt }),
      text,
      question.copied ? make("div", { className: "copied-tag", textContent: "Copied" }) : null,
      row,
    );
  }

  function list() {
    const left = questions.filter((question) => !question.copied);
    const close = button("Close", () => {
      panel.hidden = true;
      toggle.focus();
    });
    const copyNew = button("Copy questions", (event) => copyThese(left, event.currentTarget), {
      title: "Copy the questions that are not copied yet",
      disabled: !left.length,
    });
    const copyAll = button("Copy all again", (event) => copyThese(questions, event.currentTarget), {
      hidden: !questions.some((question) => question.copied),
    });
    panel.replaceChildren(
      make("b", { textContent: `Questions (${questions.length})` }),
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
        ? questions.map(item)
        : [
            make("p", {
              className: "note",
              textContent: "Select text in the guide, then Ask more or Alt+Q.",
            }),
          ]),
      make("div", { className: "row foot" }, copyNew, copyAll, close),
    );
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
    if (place) write(place);
    else if (draft) resume();
    else say("Select some text in the guide first, then press Alt+Q.", { seen: true });
  });

  // Another tab with the same guide changed the questions.
  addEventListener("storage", (event) => {
    if (event.key !== KEY || panel.querySelector("textarea")) return;
    questions = readAll();
    badge.textContent = questions.length;
    if (!panel.hidden) list();
  });

  badge.textContent = questions.length;
  if (draft) say("Your unfinished question is kept. Press Alt+Q to go on with it.", { seen: true });
})();
