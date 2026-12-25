// The last screen: what is still open, and a note of the reader's own. The guide never says whether
// to approve.
(() => {
  const prg = window.prg;
  const { all, main, make, button, say, titleOf, saved, endScreen } = prg;
  const some = (count, one, more = `${one}s`) => `${count} ${count === 1 ? one : more}`;

  // High and medium, as the list counts them. An old guide can have a risk without a level.
  const isRisk = (item) =>
    !item.dataset.settled &&
    (prg.rank(item) <= 1 || (item.matches("#risks > .card") && !item.querySelector(".chip"))) &&
    !item.querySelector("td[colspan] > a[href^='#']"); // A row that only points at its item.
  const risks = all(
    "#matters > .card, .part > .card:not(.file), #risks > .card, #impact table tr:has(td)",
    main,
  ).filter(isRisk);
  risks.sort((a, b) => prg.rank(a) - prg.rank(b));
  const files = all(".card.file, #files table tr[id]:has(td), .part table tr[id]:has(td)", main);
  const isClose = (file) =>
    file.matches(".card.file") ||
    /closely/i.test(prg.plain(file.closest("table")?.previousElementSibling?.textContent || ""));
  const closely = files.filter(isClose);
  const others = files.filter((file) => !isClose(file));
  const asks = all("ul[data-asks] > li", main);

  const has = (kept, item) => (kept[item.id] || "").split(" ").includes(item.dataset.hash);
  const isClosed = (item) => has(saved.state().closed, item);
  const wasClosed = (item) => item.id in saved.state().closed && !isClosed(item);

  const linkTo = (item, text = titleOf(item)) => {
    const link = make("a", { href: `#${encodeURIComponent(item.id)}`, textContent: text });
    if (item.matches(".card")) {
      link.classList.add("opens");
      link.setAttribute("aria-expanded", "false");
    }
    return link;
  };
  const control = (text, name, act) => {
    const one = button(text, act);
    one.ariaLabel = `${text}: ${name}`;
    one.hidden = !saved.onDisk;
    return one;
  };

  function riskRow(item) {
    const chip = item.querySelector(".chip")?.cloneNode(true);
    const closed = isClosed(item);
    const act = control(closed ? "Open again" : "Close this risk", titleOf(item), () => {
      saved.change({ do: closed ? "open" : "close", items: marksOf([item]) });
      say(closed ? "The risk is open again" : "Risk closed");
    });
    const more = wasClosed(item)
      ? make("small", { textContent: "It changed since you closed it. " })
      : null;
    return make("li", {}, chip || null, " ", linkTo(item), " ", more, act);
  }
  const marksOf = (items) => Object.fromEntries(items.map((one) => [one.id, one.dataset.hash]));

  function fileRow(item) {
    const act = control("Mark as read", titleOf(item), () => prg.markRead([item]));
    return make("li", {}, linkTo(item), " ", act);
  }
  const listOf = (items) => (items.length ? make("ul", { className: "plain" }, ...items) : null);
  const folded = (name, title, items) =>
    items.length
      ? make(
          "details",
          { className: "more", open: opened[name] || false, data: { name } },
          make("summary", { textContent: title }),
          listOf(items),
        )
      : null;
  let opened = {};

  const note = make("textarea", { rows: 4, id: "note", maxLength: 200000 }); // As reader.py.
  let typed = false; // Another tab can have changed the note. Only what was typed here is saved.
  let writing = 0;
  const keep = () => {
    clearTimeout(writing);
    writing = 0;
    note.dataset.kept = "";
    if (!typed) return;
    typed = false;
    if (note.value !== saved.state().note) saved.change({ do: "note", note: note.value });
  };
  note.dataset.kept = ""; // live.js can load the page again without a loss.
  note.addEventListener("input", () => {
    typed = true;
    delete note.dataset.kept;
    clearTimeout(writing);
    writing = setTimeout(keep, 600);
  });
  note.addEventListener("blur", keep);
  addEventListener("pagehide", keep);

  const open = make("div", { className: "openlists" });
  let shown = "";
  function paint() {
    if (!typed && note.value !== saved.state().note) note.value = saved.state().note;
    paintLists();
  }

  function paintLists() {
    const { read, closed, questions } = saved.state();
    const now = JSON.stringify([read, closed, questions]);
    if (now === shown) return; // A click that is just happening keeps its button.
    shown = now;
    const active = open.contains(document.activeElement) ? document.activeElement : null;
    const rows = () => all("li", open).filter((row) => !row.closest(".peek"));
    const at = active ? rows().indexOf(active.closest(".openlists li")) : -1;
    const peeked = prg.peeked();
    const inside = peeked && open.contains(peeked.link) ? peeked : null;
    const top = inside?.link.getBoundingClientRect().top;
    if (inside) prg.putBack(); // The item itself stands in the lists. It must not go with them.
    opened = Object.fromEntries(all("details", open).map((one) => [one.dataset.name, one.open]));
    const left = risks.filter((item) => !isClosed(item));
    const done = risks.filter(isClosed);
    const unread = closely.filter((item) => !prg.isRead(item));
    const rest = others.filter((item) => !prg.isRead(item));
    const mine = saved.questions().filter((one) => !one.closed);
    const nothing = (text) => make("p", { className: "note", textContent: text });
    const files = prg.isCopy
      ? [
          make("h3", { textContent: `Files to read closely (${closely.length})` }),
          listOf(closely.map(fileRow)) || nothing("The guide names none."),
          folded(
            "rest",
            some(others.length, "other file or group", "other files and groups"),
            others.map(fileRow),
          ),
        ]
      : [
          make("h3", {
            textContent: `Files to read closely that you did not mark as read (${unread.length})`,
          }),
          listOf(unread.map(fileRow)) ||
            nothing(closely.length ? "All are marked as read." : "The guide names none."),
          folded(
            "rest",
            `${some(rest.length, "other file or group", "other files and groups")} not marked as read`,
            rest.map(fileRow),
          ),
          make("h3", { textContent: `Your open questions (${mine.length})` }),
          listOf(mine.map(prg.questionRow)) ||
            nothing("Select text anywhere, or press Ask on an item, to add one."),
        ];
    open.replaceChildren(
      ...[
        make("h3", {
          textContent: `${prg.isCopy ? "Risks that the guide names" : "Open risks"} (${left.length})`,
        }),
        listOf(left.map(riskRow)) ||
          nothing(
            risks.length ? "You closed each one." : "The guide names none of medium or higher.",
          ),
        folded("closed", `Closed by you (${done.length})`, done.map(riskRow)),
        ...files,
        asks.length ? make("h3", { textContent: "What the guide would ask the author" }) : null,
        listOf(
          asks.map((one) => {
            const row = make("li", { innerHTML: one.innerHTML });
            if (!prg.isCopy) row.append(" ", prg.takeOver(one));
            return row;
          }),
        ),
      ].filter(Boolean),
    );
    const link = inside && all("a", open).find((one) => one.hash === inside.link.hash);
    if (link?.checkVisibility()) {
      prg.peek(link, inside.node);
      scrollBy({ top: link.getBoundingClientRect().top - top, behavior: "instant" });
    }
    // The same button when it is still there. Otherwise the name of the next one in the list, never
    // its button: a second press would do the same to an item that nobody chose.
    const same =
      active?.ariaLabel && all("button", open).find((one) => one.ariaLabel === active.ariaLabel);
    if (active && open.contains(active)) active.focus({ preventScroll: true });
    else if (active)
      (same || rows()[at]?.querySelector("a") || open.querySelector("a, button"))?.focus();
  }
  prg.paintOpen = paint;

  const label = make("label", { htmlFor: "note", textContent: "Your own note" });
  const without = make("p", {
    className: "note",
    textContent: "Notes and marks are saved only when you open this guide from the list.",
  });
  endScreen.append(
    make("h2", { textContent: prg.isCopy ? "Risks and questions" : "What is open" }),
    make("p", {
      className: "note",
      textContent: prg.isCopy
        ? "The risks, files and questions of this guide. It does not say whether to approve."
        : "A risk stays open until you close it or a later version of the guide finds it fixed. The decision about this pull request is yours.",
    }),
    open,
    ...(prg.isCopy ? [] : [make("h3", {}, label), saved.onDisk ? note : without]),
  );
  prg.startEnd = () => {
    if (prg.views.length > 1) {
      endScreen.append(make("h3", { textContent: "Read on" }), prg.waysToRead());
    }
    paint();
    document.addEventListener("prg-saved", paint);
  };
})();
