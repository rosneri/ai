// Prepares the review: older guides get what the page expects, items get an address, and the
// most important ones come first.
(() => {
  const prg = window.prg;
  const { main, all, make, slug, titleOf } = prg;

  // Guides from before 0.5.0 carry their own controls. The page makes them now.
  all("#modes, #paths, .walknav", main).forEach((old) => old.remove());

  const RANK = { high: 0, medium: 1, low: 2, info: 3 };
  function rank(item) {
    const chip = item.querySelector(".chip");
    const level =
      item.dataset.severity || (chip && [...chip.classList].find((name) => name in RANK));
    return level in RANK ? RANK[level] : 4;
  }
  prg.rank = rank;
  for (const query of [
    "#matters > .card",
    ".part > .card:not(.file)",
    "#risks > .card",
    "#overcomplication > .card",
    "#overengineering > .card",
    "#suggestions > .card",
    "#impact table tr:not(:first-child)",
    "#impact .jump",
  ]) {
    const items = all(query, main);
    if (items.length < 2) continue;
    const place = document.createComment("");
    items[0].before(place);
    items.toSorted((a, b) => rank(a) - rank(b)).forEach((item) => place.before(item));
    place.remove();
  }

  // An address made from the title stays with its item when other items come and go.
  for (const item of all(".card:has(h4), #impact table tr:has(td), .step", main)) {
    if (item.id) continue;
    const part = item.closest(".walk, details.sec")?.id || "item";
    const start = `${part}-${slug(titleOf(item)) || "untitled"}`;
    let id = start;
    for (let number = 2; document.getElementById(id); number += 1) id = `${start}-${number}`;
    item.id = id;
  }

  const apart = all(":scope > details.sec[data-na]", main);
  let group = document.getElementById("notaffected");
  if (apart.length && !group) {
    group = make(
      "details",
      { className: "sec", id: "notaffected" },
      make("summary", { textContent: "Not affected by this PR" }),
    );
    main.append(group);
  }
  if (group) {
    group.append(...apart);
    group.hidden = !apart.length;
  }

  // How long it takes to read a part, as first.py counts it.
  prg.minutes = (root) => {
    const background = "#why, #journey, #arch, #data, #modules, #api";
    const parts = root
      ? [root]
      : all(":scope > details.sec", main).filter((one) => !one.matches(background));
    let [words, drawings, code] = [0, 0, 0];
    for (const part of parts) {
      drawings += all("pre.mermaid, .mini", part).length;
      for (const pre of all("pre:not(.mermaid)", part)) {
        const lines = pre.textContent.trimEnd().split("\n");
        const isDiff = pre.querySelector('code[data-lang="diff"]');
        const gone = isDiff ? lines.filter((line) => line.startsWith("-")).length : 0;
        code += lines.length - gone + gone / 3;
      }
      const text = document.createTreeWalker(part, NodeFilter.SHOW_TEXT, (node) =>
        node.parentElement.closest("pre, .mini, summary, .basis, svg")
          ? NodeFilter.FILTER_REJECT
          : NodeFilter.FILTER_ACCEPT,
      );
      while (text.nextNode()) words += (text.currentNode.data.match(/\S+/g) || []).length;
    }
    return Math.max(1, Math.ceil(words / 200 + drawings / 5 + code / 30));
  };

  // Guides from before 0.7.0 get the first screen from what they hold, and the order of now.
  if (!document.getElementById("start")) {
    firstScreen();
    const ORDER =
      "matters files impact risks overcomplication overengineering rcomments suggestions notread why journey arch data modules api".split(
        " ",
      );
    const place = (section) => ORDER.indexOf(section.id) + 1 || ORDER.length + 1;
    const sections = all(":scope > details.sec", main);
    main.append(...sections.toSorted((a, b) => place(a) - place(b)));
    for (const id of ORDER.slice(ORDER.indexOf("why"))) {
      const section = document.getElementById(id);
      if (section) section.dataset.background = "";
    }
    const PARTS = { why: "Why this task", rcomments: "Reviewer comments" };
    const missing = Object.keys(PARTS).filter((id) => !document.getElementById(id));
    if (missing.length && sections.length) {
      const names = missing.map((id) => PARTS[id]).join(", ");
      main.append(
        make("p", { className: "note", textContent: `Not in this older guide: ${names}` }),
      );
    }
  }

  function firstScreen() {
    const rows = [];
    const add = (name, ...value) => {
      const known = value.filter(Boolean);
      const missing = "Not in this older guide.";
      rows.push(
        make("dt", { textContent: name }),
        make("dd", {}, ...(known.length ? known : [missing])),
      );
    };
    const old = document.getElementById("tldr");
    add("What it does", old?.querySelector(".tldr ul, ul.tldr, ul, p"));
    const size = document.querySelector(".card.size, .size");
    add("Size", ...(size ? sizeOf(size) : []));
    const [worst] = all("#matters > .card", main);
    const chip = worst?.querySelector(".chip");
    add(
      "Main risk",
      worst && make("span", {}, ...(chip ? [chip.cloneNode(true), " "] : []), `${titleOf(worst)} `),
      worst && make("a", { href: `#${worst.id}`, textContent: "Why" }),
    );
    const begin = document.querySelector("#files table tr td")?.parentElement;
    add(
      "Start with",
      begin && make("a", { href: `#${begin.id}`, textContent: titleOf(begin) }),
      begin && `. ${prg.plain(begin.cells[1]?.textContent || "")}`,
    );
    old?.remove();
    const minutes = prg.minutes();
    add("Reading time", `About ${minutes === 1 ? "1 minute" : `${minutes} minutes`} for Detailed.`);
    const screen = make("section", { id: "start" }, make("dl", { className: "points" }, ...rows));
    prg.header().after(screen);
  }

  // The bar of an older guide in the form of now: plain segments, and their names under it.
  function sizeOf(card) {
    const segments = all(".bar > span", card);
    const legend = make("div", { className: "legend" });
    for (const part of segments) {
      const words = prg.plain(part.textContent);
      const dot = make("i", { className: `dot ${part.className}` });
      if (words) legend.append(make("span", {}, dot, words), " ");
      part.replaceChildren();
    }
    const bar = card.querySelector(".bar");
    const about = all(":scope > div", card).find((one) => /Size:/.test(one.textContent));
    const words = about && prg.plain(about.textContent).replace(/^Size:\s*/, "");
    return [words && make("div", { textContent: words }), bar, segments.length ? legend : null];
  }

  // In a narrow place each cell stands on its own line, with the name of its column.
  for (const table of all("details.sec table", main)) {
    const heads = all("tr", table)[0]?.querySelectorAll("th") || [];
    if (!heads.length) continue;
    table.classList.add("stacks");
    table.setAttribute("role", "table");
    for (const row of all("tr", table)) {
      row.setAttribute("role", "row");
      let at = 0;
      for (const cell of row.cells) {
        cell.setAttribute("role", cell.matches("th") ? "columnheader" : "cell");
        if (at && cell.matches("td") && heads[at]) {
          const copy = heads[at].cloneNode(true);
          all(".how", copy).forEach((extra) => extra.remove());
          cell.dataset.head = prg.plain(copy.textContent);
        }
        at += cell.colSpan;
      }
    }
  }

  prg.endScreen = make("section", { id: "end" });
  main.append(prg.endScreen);

  // A long paragraph becomes bullets, one sentence each.
  for (const paragraph of all(
    ".card p:not(.note, .na, .without, .guard), details.more p, #risks p, #overcomplication p, #overengineering p, #suggestions p, #notread p",
    main,
  )) {
    const text = paragraph.textContent;
    if (text.length < 50 || paragraph.closest("details.src")) continue;
    const inner = paragraph.children[0];
    const bold =
      paragraph.children.length === 1 &&
      inner.matches("b, strong") &&
      inner.textContent.trim() === text.trim();
    const sentences = (bold ? inner : paragraph).innerHTML.split(/(?<=[.!?])\s+(?=[A-Z<])/);
    if (sentences.length < (bold ? 2 : 3) || (!bold && text.length < 180)) continue;
    const list = make("ul", { className: "pts" });
    for (const sentence of sentences) {
      list.append(make("li", { innerHTML: bold ? `<b>${sentence}</b>` : sentence }));
    }
    paragraph.replaceWith(list);
  }
})();
