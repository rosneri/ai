// A risk is written out once. A link to it from elsewhere opens it right there: the item itself moves
// next to the link, with its marks and pictures, and goes back when it is closed.
(() => {
  const prg = window.prg;
  const { main, make, button, onEscape, titleOf } = prg;
  let open = null;

  // The part of the guide that an item belongs to, also while it stands elsewhere.
  prg.homeOf = (node) => {
    const away = open && open.box.contains(node);
    return (away ? open.place : node).closest(".walk, details.sec, #start");
  };

  // Changes the page above the link without moving the link on the screen.
  function still(link, change) {
    prg.release();
    const before = link.getBoundingClientRect().top;
    change();
    scrollBy({ top: link.getBoundingClientRect().top - before, behavior: "instant" });
  }

  prg.putBack = () => {
    if (!open) return false;
    const { place, node, box, link } = open;
    place.replaceWith(node);
    box.remove();
    link.setAttribute("aria-expanded", "false");
    open = null;
    return true;
  };

  // The link that has an item open next to it, and that item.
  prg.peeked = () => open && { link: open.link, node: open.node };

  function close() {
    if (!open) return false;
    const { link } = open;
    still(link, prg.putBack);
    link.focus({ preventScroll: true });
    return true;
  }

  // Returns whether the link opened or closed an item here. Other links go to their place.
  prg.peek = (link, node) => {
    if (!node.matches(".card:has(h4)") || node.contains(link)) return false;
    if (link.closest(".popover, .askui, .newsbox, .peek")) return false;
    if (open?.link === link) return close();
    still(link, () => {
      prg.putBack();
      const go = button("Show it in its place", () => prg.go(node, { flash: true, focus: true }));
      const inside = make("div", { className: "row" }, button("Close", close), go);
      const box = make(
        "div",
        { className: "peek", role: "group", ariaLabel: titleOf(node) },
        inside,
      );
      const place = make("p", { className: "note away" });
      place.textContent = `“${titleOf(node)}” is open where you clicked.`;
      node.before(place);
      box.append(node);
      const row = link.closest("tr");
      const holder = link.closest("li, dd, p, figcaption, td, .jump") || link;
      let around = box;
      if (row) {
        const width = [...row.cells].reduce((sum, cell) => sum + cell.colSpan, 0);
        around = make("tr", { className: "peekrow" }, make("td", { colSpan: width }, box));
        row.after(around);
      } else if (holder.matches("li, dd")) holder.append(box);
      else holder.after(box);
      open = { link, node, place, box: around };
      link.setAttribute("aria-expanded", "true");
    });
    document.dispatchEvent(new CustomEvent("prg-peek", { detail: node }));
    prg.focusOn(node);
    return true;
  };

  onEscape(close);
  let printed = null;
  document.addEventListener("prg-paper", ({ detail: on }) => {
    if (on) {
      printed = prg.peeked();
      prg.putBack();
    } else if (printed) {
      prg.peek(printed.link, printed.node);
      printed = null;
    }
  });

  // A link that opens something says so to a screen reader.
  prg.ready = () => {
    for (const link of prg.all("a[href^='#']", main)) {
      const node = document.getElementById(decodeURIComponent(link.hash.slice(1)));
      const opens = node?.matches(".card:has(h4)") && !node.contains(link);
      if (opens && !link.closest(".newsbox")) {
        link.classList.add("opens");
        link.setAttribute("aria-expanded", "false");
      }
    }
  };
  prg.ready();
})();
