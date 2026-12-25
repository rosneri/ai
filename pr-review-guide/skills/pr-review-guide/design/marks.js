// What is new since the reader was here, and marks for what was read. A mark holds for the text
// it was given to: when the code or the words change, the item is unread again.
(() => {
  const prg = window.prg;
  const { main, all, make, button, say, titleOf, saved } = prg;
  const NEWS = { new: "New", changed: "Changed", settled: "Settled" };
  const parts = all(".card:has(h4), #impact table tr[id], #files table tr[id], .step", main);

  // A guide from before 0.6.0 has no marks of its own for the text of its items.
  function markOf(text) {
    let sum = 5381;
    for (const letter of text.replace(/\s+/g, "")) sum = (sum * 33 + letter.codePointAt(0)) >>> 0;
    return sum.toString(36);
  }
  for (const part of parts) part.dataset.hash ||= markOf(part.textContent);

  const items = all("[data-hash][id]", main);
  const sections = all("details.sec[id]:not([data-na], #notaffected)", main).filter(
    (section) => section.dataset.hash || section.querySelector("[data-hash]"),
  );
  const isRead = (item) => (saved.read()[item.id] || "").split(" ").includes(item.dataset.hash);
  const within = (node) => items.filter((item) => node === item || node.contains(item));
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
    const mark = button("", (event) => {
      event.preventDefault(); // A section's button stands in its title, which folds it.
      toggle(node);
    });
    mark.className = "markread";
    mark.hidden = !saved.onDisk;
    let place = node;
    if (node.matches("details")) place = node.querySelector("summary");
    else if (node.matches(".card")) place = node.querySelector("h4");
    else if (node.matches(".step")) place = node.querySelector("h2") || node;
    else place = node.cells[0];
    const box = make("span", { className: "marks" }, label, mark);
    if (node.matches(".step, .card")) place.after(box);
    else place.append(box);
    return { node, name, label, mark };
  });

  // The first thing on the page while something is new.
  const list = make("ul", { className: "pts" });
  const heading = make("b");
  const commits = document.getElementById("since");
  const allRead = button("Mark all as read", () => {
    markRead(items.filter(isNews));
    prg.main.querySelector("h1").scrollIntoView({ block: "center" });
  });
  allRead.hidden = !saved.onDisk;
  const box = make(
    "div",
    { className: "card newsbox", id: "news", hidden: true },
    make("div", { className: "row" }, heading, allRead),
    list,
  );
  if (commits) box.append(commits);
  (document.getElementById("gaps") || prg.header()).after(box);
  const jump = button("", () => prg.main.scrollIntoView());
  jump.className = "newsjump";
  document.getElementById("toc").before(jump);

  function paint() {
    const fresh = items.filter(isNews);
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
    const count = fresh.length === 1 ? "1 item" : `${fresh.length} items`;
    heading.textContent = saved.onDisk
      ? `Since you last read: ${count}`
      : `New in this version: ${count}`;
    jump.textContent = `What is new (${fresh.length})`;
    list.replaceChildren(
      ...fresh.map((item) => {
        const part = item.closest("details.sec, .walk");
        const where = part === item ? "" : part.matches(".walk") ? part.id : titleOf(part);
        const link = make("a", { href: `#${encodeURIComponent(item.id)}` });
        link.textContent = holders.find(({ node }) => node === item)?.name || titleOf(item);
        const word = make("span", { className: "news", textContent: NEWS[item.dataset.news] });
        return make("li", {}, word, " ", link, where ? `, ${where}` : "");
      }),
    );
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
    const text = "Marks and questions are saved only when you open this guide from the list.";
    prg.header().after(make("p", { className: "meta", textContent: text }));
  }
  document.addEventListener("prg-saved", paint);
  document.addEventListener("prg-view", contents);
  prg.hasNews = () => items.some(isNews);
  paint();
})();
