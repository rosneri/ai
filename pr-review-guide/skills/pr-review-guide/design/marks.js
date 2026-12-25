// What is new since the reader was here, and marks for what was read. A mark holds for the text
// it was given to: when the code or the words change, the item is unread again.
(() => {
  const prg = window.prg;
  const { main, all, make, button, say, titleOf, saved } = prg;
  const NAMES = { lesson: "Lesson", story: "Story", technical: "Technical" };
  const NEWS = { new: "New", changed: "Changed", settled: "Settled" };
  const parts = all(".card:has(h4), #impact table tr[id], #files table tr[id], .step", main);

  // A guide from before 0.6.0 has no marks of its own for the text of its items.
  function markOf(text) {
    let sum = 5381;
    for (const letter of text.replace(/\s+/g, "")) sum = (sum * 33 + letter.codePointAt(0)) >>> 0;
    return sum.toString(36);
  }
  for (const part of parts) part.dataset.hash ||= markOf(part.textContent);

  const items = all("[data-hash][id]:not(#start, [data-na])", main);
  const sections = all("details.sec[id]:not([data-na], #notaffected)", main).filter(
    (section) => section.dataset.hash || section.querySelector("[data-hash]"),
  );
  const isRead = (item) => (saved.read()[item.id] || "").split(" ").includes(item.dataset.hash);
  // Kept, because an item can stand next to a link to it for a while.
  const held = new Map();
  const within = (node) => {
    if (!held.has(node))
      held.set(
        node,
        items.filter((item) => node === item || node.contains(item)),
      );
    return held.get(node);
  };
  const isNews = (item) => item.dataset.news in NEWS && !(saved.onDisk && isRead(item));

  function toggle(node) {
    const inside = within(node);
    if (inside.every(isRead)) {
      saved.change({ do: "unread", items: inside.map((item) => item.id) });
      say("Marked as not read");
    } else {
      markRead(inside);
    }
  }
  function markRead(list) {
    const marks = Object.fromEntries(list.map((item) => [item.id, item.dataset.hash]));
    saved.change({ do: "read", items: marks });
    say("Marked as read");
  }

  // Each item and each section has its button and its label.
  const holders = [...new Set([...sections, ...parts])].map((node) => {
    const name = titleOf(node);
    const label = make("span", { className: "news", hidden: true });
    const mark = button("", () => toggle(node));
    mark.className = "markread";
    mark.hidden = !saved.onDisk;
    let place = node;
    if (node.matches("details")) place = node.querySelector("summary");
    else if (node.matches(".card")) place = node.querySelector("h4");
    else if (node.matches(".step")) place = node.querySelector("h2") || node;
    else place = node.cells[0];
    // With the keyboard or a finger, a question about the whole item is easier than a selection.
    const ask = button("Ask", () => prg.askAbout(node));
    ask.className = "markread";
    ask.ariaLabel = `Ask about: ${name}`;
    const box = make(
      "span",
      { className: "marks" },
      label,
      node.matches("details") ? null : ask,
      mark,
    );
    if (prg.isCopy) return { node, name, label, mark };
    if (node.matches(".step, .card, details")) place.after(box);
    else place.append(box);
    return { node, name, label, mark };
  });

  // The first thing on the page while something is new.
  const TOP = 3;
  const list = make("ul", { className: "plain" });
  const more = make("ul", { className: "plain" });
  const others = make("details", { className: "more" }, make("summary"), more);
  const heading = make("b");
  const commits = document.getElementById("since");
  const allRead = button("Mark all as read", () => {
    markRead(items.filter(isNews));
    prg.focusOn(document.getElementById("start"));
  });
  allRead.hidden = !saved.onDisk;
  const box = make(
    "div",
    { className: "card newsbox", id: "news", hidden: true },
    make("div", { className: "row" }, heading, allRead),
    list,
    make("div", { className: "row folds" }, others, commits),
  );
  document.getElementById("start").prepend(box);
  const jump = make("a", { className: "newsjump", href: "#start" });
  document.getElementById("views").after(jump);
  const kinds = Object.keys(NEWS);
  const first = (one, other) =>
    prg.rank(one) - prg.rank(other) ||
    kinds.indexOf(one.dataset.news) - kinds.indexOf(other.dataset.news);

  function paint() {
    const fresh = items.filter(isNews).toSorted(first);
    for (const { node, name, label, mark } of holders) {
      const read = within(node).every(isRead);
      node.classList.toggle("isread", saved.onDisk && read);
      mark.textContent = read ? "✓ Read" : "Mark as read";
      mark.setAttribute("aria-pressed", read);
      mark.ariaLabel = `${read ? "Read" : "Mark as read"}: ${name}`;
      label.hidden = !isNews(node);
      label.textContent = NEWS[node.dataset.news] || "";
      node.classList.toggle("isnews", isNews(node));
    }
    box.hidden = !fresh.length;
    jump.hidden = !fresh.length;
    const count = kinds
      .map((kind) => [fresh.filter((item) => item.dataset.news === kind).length, kind])
      .filter(([many]) => many)
      .map(([many, kind]) => `${many} ${kind}`)
      .join(", ");
    heading.textContent = `${saved.onDisk ? "Since you last read" : "New in this version"}: ${count}`;
    jump.textContent = `What is new (${fresh.length})`;
    const rows = fresh.map((item) => {
      const part = prg.homeOf(item);
      const where = part === item ? "" : part.matches(".walk") ? NAMES[part.id] : titleOf(part);
      const link = make("a", { href: `#${encodeURIComponent(item.id)}` });
      link.textContent = holders.find(({ node }) => node === item)?.name || titleOf(item);
      const word = make("span", { className: "news", textContent: NEWS[item.dataset.news] });
      return make("li", {}, word, " ", link, where ? `, ${where}` : "");
    });
    list.replaceChildren(...rows.slice(0, TOP));
    more.replaceChildren(...rows.slice(TOP));
    others.hidden = rows.length <= TOP;
    others.firstChild.textContent = `${rows.length - TOP} more`;
    contents();
  }

  // The contents show what is read and what is new.
  function contents() {
    for (const link of document.getElementById("toc").children) {
      const node = document.getElementById(decodeURIComponent(link.hash.slice(1)));
      const inside = node ? within(node) : [];
      link.classList.toggle("isread", inside.length > 0 && inside.every(isRead));
      link.classList.toggle("isnews", inside.some(isNews));
    }
  }

  if (!saved.onDisk) {
    const text = prg.isCopy
      ? "This is a copy of a guide that Claude wrote for a person who reviews this pull request. It can be wrong, and it does not follow later changes."
      : "You opened the file itself. To keep marks, notes and questions, open it from the list of guides: ask Claude to show your review guides.";
    document.getElementById("start").append(make("p", { className: "note", textContent: text }));
  }
  document.addEventListener("prg-saved", paint);
  document.addEventListener("prg-view", contents);
  Object.assign(prg, { isRead, markRead });
  paint();
})();
