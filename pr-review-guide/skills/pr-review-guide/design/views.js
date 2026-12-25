// Lesson, Story, Technical and Detailed. Every place in the guide has an address, so the
// browser's Back and Forward go where the reader was, and a reload stays there.
(() => {
  const prg = window.prg;
  const { main, all, make, button, store, say, titleOf, saved } = prg;
  const VIEW_KEY = `prg-view:${prg.page}`;
  const NAMES = { lesson: "Lesson", story: "Story", technical: "Technical", detailed: "Detailed" };
  const human = document.getElementById("human");
  const toc = document.getElementById("toc");
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  const walks = {};
  for (const name of ["lesson", "story", "technical"]) {
    const root = document.getElementById(name);
    const steps = root ? all(".step", root) : [];
    if (steps.length) walks[name] = { root, steps };
    else root?.remove();
  }
  const views = [...Object.keys(walks), "detailed"];
  const sections = () =>
    all(":scope > details.sec[id]", main).filter((s) => !s.hidden && s.id !== "notaffected");

  // The section under the top of the window. After a jump it is the one that was asked for: the
  // last ones are too short to reach the top.
  let asked = null;
  let askedAt = 0; // Where the page stood then. When it stands elsewhere, the reader moved it.
  const current = () =>
    asked ||
    sections().findLast((section) => section.getBoundingClientRect().top <= 90) ||
    sections()[0];

  let view = "";
  let step = null;
  let started = false;
  let whole = false; // All steps of a walk below each other.

  const tabs = make("div", { className: "views", role: "group", ariaLabel: "Ways to read" });
  for (const name of views)
    tabs.append(button(NAMES[name], () => open(name), { data: { view: name } }));
  (human || main.querySelector("details.sec")).before(tabs);
  const missing = ["lesson", "story", "technical"].filter((name) => !walks[name]);
  if (missing.length) {
    const names = missing.map((name) => NAMES[name]).join(", ");
    tabs.append(
      make("span", { className: "note", textContent: `Not in this older guide: ${names}` }),
    );
  }

  const back = button("Back", () => move(-1));
  const next = button("Next", () => move(1));
  const count = make("span", { className: "place" });
  const wholeButton = button("Show all steps", () => {
    whole = !whole;
    paint();
    step.scrollIntoView({ block: "start" });
  });
  const bar = make(
    "nav",
    { className: "walknav", ariaLabel: "Steps" },
    back,
    count,
    next,
    wholeButton,
  );
  human?.append(bar);

  const address = (node) => `#${encodeURIComponent(node.id)}`;
  // The part of the review that an address names.
  function named(hash) {
    let node = null;
    try {
      node = document.getElementById(decodeURIComponent(hash.slice(1)));
    } catch {
      // Not an address of this page.
    }
    return node && main.contains(node) ? node : null;
  }

  const walkOf = (node) => Object.keys(walks).find((name) => walks[name].root.contains(node));

  function neighbour(direction) {
    const { steps } = walks[view];
    const other = steps[steps.indexOf(step) + direction];
    if (other) return other;
    const walk = walks[views[views.indexOf(view) + direction]];
    return walk ? walk.steps.at(direction > 0 ? 0 : -1) : null;
  }

  function contents() {
    const parts = walks[view] ? walks[view].steps : sections();
    toc.replaceChildren(
      ...parts.map((part) => make("a", { href: address(part), textContent: titleOf(part) })),
    );
    mark(walks[view] ? step : current());
  }

  function mark(part) {
    for (const link of toc.children) {
      if (part && named(link.hash) === part) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
  }

  function paint() {
    const walk = walks[view];
    document.body.dataset.view = view;
    document.body.classList.toggle("walking", Boolean(walk));
    for (const tab of tabs.children) tab.setAttribute("aria-pressed", tab.dataset.view === view);
    for (const [name, { root }] of Object.entries(walks)) root.hidden = name !== view;
    if (walk) {
      const at = walk.steps.indexOf(step);
      walk.steps.forEach((one) => {
        one.hidden = !whole && one !== step;
      });
      count.textContent = whole
        ? `All ${walk.steps.length} steps`
        : `${at + 1} of ${walk.steps.length}`;
      back.hidden = next.hidden = whole;
      back.disabled = !neighbour(-1);
      const after = neighbour(1);
      next.disabled = !after;
      next.textContent = after && walkOf(after) !== view ? `Next: ${NAMES[walkOf(after)]}` : "Next";
      wholeButton.textContent = whole ? "One step at a time" : "Show all steps";
    }
    contents();
    if (started) keepPlace(walk ? step : current());
    document.dispatchEvent(new CustomEvent("prg-view", { detail: view }));
  }

  // Shows a place in the guide, whatever view, fold or mode hides it now.
  function show(node, { block = "start", flash = false, focus = false } = {}) {
    const name = walkOf(node) || "detailed";
    const target = node.closest(".step");
    if (name !== view || (target && target !== step)) {
      view = name;
      if (target) step = target;
      whole = whole && Boolean(target);
      store.set(VIEW_KEY, view);
      paint();
    }
    for (let up = node; up && up !== main; up = up.parentElement) {
      if (up.tagName === "DETAILS") up.open = true;
    }
    asked = target ? null : sections().find((section) => section.contains(node)) || null;
    if (started && asked) {
      mark(asked);
      keepPlace(asked);
    }
    document.dispatchEvent(new CustomEvent("prg-show", { detail: node }));
    // A step shows its views too, and the first section shows the title.
    if (target === node && !whole) settle(tabs, "start");
    else settle(node === sections()[0] ? main : node, block);
    if (focus) {
      const heading = node.querySelector("h2, h4, summary") || node;
      if (!heading.matches("summary")) heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
    }
    if (flash && !calm) {
      node.classList.remove("flash");
      void node.offsetWidth;
      node.classList.add("flash");
    }
  }

  // Diagrams and diffs arrive late and push the page down. Stay with the place until the
  // reader moves.
  let watching = null;
  function settle(node, block) {
    watching?.disconnect();
    const go = () => {
      node.scrollIntoView({ block });
      askedAt = scrollY;
    };
    go();
    watching = new ResizeObserver(go);
    watching.observe(main);
  }
  for (const name of ["wheel", "touchstart", "pointerdown", "keydown"]) {
    const moved = (event) => {
      watching?.disconnect();
      // The arrow keys go on from the section that was asked for.
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") asked = null;
    };
    addEventListener(name, moved, { passive: true, capture: true });
  }

  // Goes to a place and writes it in the address, so Back returns to where the reader was.
  function go(node, options = {}) {
    if (named(location.hash) !== node) history.pushState(null, "", address(node));
    show(node, options);
  }

  function open(name) {
    if (name === view) return;
    if (walks[name]) go(walks[name].steps[remembered[name] ?? 0]);
    else go(sections()[0]);
    say(`${NAMES[name]} view`);
  }

  // A view remembers its step while the page is open.
  const remembered = {};
  document.addEventListener("prg-view", () => {
    if (walks[view]) remembered[view] = walks[view].steps.indexOf(step);
  });

  function move(direction) {
    if (!walks[view]) {
      const list = sections();
      const target = list[Math.max(0, list.indexOf(current()) + direction)];
      if (target) go(target);
      return;
    }
    const target = neighbour(direction);
    if (target) go(target, { focus: true });
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[href^='#']");
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
    const node = named(link.hash);
    if (!node) return;
    event.preventDefault();
    const inText = !link.closest("#toc");
    go(node, { block: inText && !node.matches(".sec, .step") ? "center" : "start", flash: inText });
  });
  // The place is saved a moment after the reader stops moving.
  let saving = 0;
  function keepPlace(node) {
    if (!node?.id || !saved.onDisk) return;
    clearTimeout(saving);
    saving = setTimeout(() => {
      if (saved.place() !== address(node)) saved.change({ do: "place", place: address(node) });
    }, 700);
  }

  addEventListener("popstate", () => {
    const node = named(location.hash);
    if (node) show(node);
  });
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    if (event.target.closest("textarea, input, select, [contenteditable], .popover, pre, .dview"))
      return;
    if (document.body.classList.contains("focus")) return;
    event.preventDefault();
    move(event.key === "ArrowRight" ? 1 : -1);
  });

  // In Detailed the contents mark the section under the top of the window.
  let waiting = false;
  addEventListener(
    "scroll",
    () => {
      if (waiting || walks[view]) return;
      waiting = true;
      requestAnimationFrame(() => {
        waiting = false;
        if (walks[view]) return;
        if (Math.abs(scrollY - askedAt) > 4) asked = null;
        mark(current());
        keepPlace(current());
      });
    },
    { passive: true },
  );

  Object.assign(prg, { show, go, sections, views, view: () => view, step: () => step });

  prg.start = () => {
    const wanted = named(location.hash);
    const place = wanted || named(saved.place());
    if (place && (wanted || !prg.hasNews())) {
      show(place, { block: place.matches(".sec, .step") ? "start" : "center" });
    } else {
      // The top of the page, where it says what is new, in the view the reader used last.
      const last = place ? walkOf(place) || "detailed" : store.get(VIEW_KEY);
      view = views.includes(last) ? last : views[0];
      step = (place?.closest(".step") ?? walks[view]?.steps[0]) || null;
      paint();
    }
    const here = place || step || sections()[0];
    // With news the page opens at its top. An address would move it away from there.
    if (here && !wanted && !prg.hasNews()) history.replaceState(null, "", address(here));
    started = true;
  };
})();
