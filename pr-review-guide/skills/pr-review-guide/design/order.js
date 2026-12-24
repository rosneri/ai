// Prepares the review: older guides get what the page expects, items get an address, and the
// most important ones come first.
(() => {
  const { main, all, make, slug, titleOf } = window.prg;

  // Guides from before 0.5.0 carry their own controls. The page makes them now.
  all("#modes, #paths, .walknav", main).forEach((old) => old.remove());

  const RANK = { high: 0, medium: 1, low: 2, info: 3 };
  function rank(item) {
    const chip = item.querySelector(".chip");
    const level =
      item.dataset.severity || (chip && [...chip.classList].find((name) => name in RANK));
    return level in RANK ? RANK[level] : 4;
  }
  for (const query of [
    "#matters > .card",
    "#risks > .card",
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
  for (const item of all(".card:has(h4), #impact table tr:not(:first-child), .step", main)) {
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

  // A guide from an earlier version can lack a part that the design has a place for.
  const PARTS = { why: "Why this task", rcomments: "Reviewer comments" };
  const missing = Object.keys(PARTS).filter((id) => !document.getElementById(id));
  if (missing.length && main.querySelector("details.sec")) {
    const names = missing.map((id) => PARTS[id]).join(", ");
    main.append(make("p", { className: "note", textContent: `Not in this older guide: ${names}` }));
  }

  // A long paragraph becomes bullets, one sentence each.
  for (const paragraph of all(
    ".card p:not(.note, .na, .without, .guard), details.more p, #risks p, #suggestions p, #notread p",
    main,
  )) {
    const text = paragraph.textContent;
    if (text.length < 50 || paragraph.closest("details.src, .size")) continue;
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
