// The first screen, Lesson, Story, Technical, Detailed and the last screen. Every place in the guide
// has an address, so the browser's Back and Forward go where the reader was, and a reload stays there.
// A short guide is one page: everything stands below each other.
(() => {
  const prg = window.prg;
  const { main, all, make, button, say, titleOf, saved } = prg;
  const NAMES = {
    start: "Start",
    lesson: "Lesson",
    story: "Story",
    technical: "Technical",
    detailed: "Detailed",
    end: prg.isCopy ? "Risks and questions" : "What is open",
  };
  const FOR = {
    lesson: "The ground, for a newcomer",
    story: "One real case, from start to end",
    technical: "Files, functions and decisions",
    detailed: "Everything, to judge the change",
  };
  const human = document.getElementById("human");
  const toc = document.getElementById("toc");
  const short = main.dataset.shape === "short";
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const screens = { start: document.getElementById("start"), end: prg.endScreen };

  const walks = {};
  for (const name of ["lesson", "story", "technical"]) {
    const root = document.getElementById(name);
    const steps = root ? all(".step", root) : [];
    if (steps.length) walks[name] = { root, steps };
    else root?.remove();
  }
  const views = short ? ["detailed"] : ["start", ...Object.keys(walks), "detailed", "end"];
  const sections = () =>
    all(":scope > details.sec[id]", main).filter((s) => !s.hidden && s.id !== "notaffected");
  const places = () => (short ? [screens.start, ...sections(), screens.end] : sections());

  // The section under the top of the window. After a jump it is the one that was asked for: the
  // last ones are too short to reach the top.
  let asked = null;
  let askedAt = 0; // Where the page stood then. When it stands elsewhere, the reader moved it.
  const current = () => {
    if (asked) return asked;
    const shown = places().filter((one) => one.getClientRects().length); // Focus mode hides some.
    return (
      shown.findLast((one) => one.getBoundingClientRect().top <= 90) || shown[0] || places()[0]
    );
  };

  let view = "";
  let step = null;
  let started = false;
  let whole = false; // All steps of a walk below each other.
  const remembered = {}; // A view remembers its step while the page is open.
  let spot = null; // Detailed is long, so it remembers the lines at the top of the window.

  const address = (node) => `#${encodeURIComponent(node.id)}`;
  const firstOf = (name) =>
    screens[name] || walks[name]?.steps[remembered[name] ?? 0] || sections()[0];

  // The ways to read, in the sidebar.
  const list = document.getElementById("views");
  // The guide says them since 0.7.0. Before, they are counted before the buttons add their words.
  const times = {};
  for (const name of Object.keys(FOR)) {
    const root = walks[name]?.root;
    times[name] = Number((root || main).dataset.minutes) || prg.minutes(root);
  }
  const tabs = short
    ? []
    : views.map((name) => {
        const minutes = FOR[name] ? times[name] : 0;
        const time = minutes ? make("small", { textContent: ` ${minutes} min` }) : null;
        const link = make("a", { data: { view: name } }, NAMES[name], time);
        link.href = address(firstOf(name));
        return link;
      });
  list.append(...tabs);
  list.hidden = short;
  const missing = ["lesson", "story", "technical"].filter((name) => !walks[name]);
  if (missing.length && missing.length < 3 && !main.dataset.shape) {
    const names = missing.map((name) => NAMES[name]).join(", ");
    list.append(make("small", { textContent: `Not in this older guide: ${names}` }));
  }

  // The same ways to read with what they are for, on the first and the last screen.
  prg.waysToRead = (without = []) =>
    make(
      "div",
      { className: "ways" },
      ...views
        .filter((name) => FOR[name] && !without.includes(name))
        .map((name) => {
          const link = make(
            "a",
            { className: "way", data: { view: name } },
            make("b", { textContent: NAMES[name] }),
            make("span", { textContent: FOR[name] }),
            make("small", { textContent: `About ${times[name]} min` }),
          );
          link.href = address(firstOf(name));
          return link;
        }),
    );

  const back = button("Back", () => move(-1));
  const next = button("Next", () => move(1));
  next.className = "primary";
  const count = make("span", { className: "place" });
  const wholeButton = button("Show all steps", () => {
    whole = !whole;
    paint();
    prg.keepMode({ whole });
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

  // Which guide this is, where the title does not show.
  const title = make("a", { className: "guidetitle", href: "#start" });
  title.textContent = prg.plain(main.querySelector("h1")?.textContent || document.title);
  if (!short) main.prepend(title);

  // The part of the review that an address names.
  function named(hash) {
    let id = "";
    try {
      id = decodeURIComponent(hash.slice(1));
    } catch {
      return null; // Not an address of this page.
    }
    const walk = Object.hasOwn(walks, id) ? walks[id] : null;
    const node = walk ? walk.steps[0] : document.getElementById(id === "tldr" ? "start" : id);
    return node && main.contains(node) && node !== main ? node : null;
  }

  const walkOf = (node) => Object.keys(walks).find((name) => walks[name].root.contains(node));
  const viewOf = (node) =>
    (!short && Object.keys(screens).find((name) => screens[name].contains(node))) ||
    walkOf(node) ||
    "detailed";

  // Every way to read ends on the last screen.
  function neighbour(direction) {
    const steps = walks[view]?.steps;
    const other = steps?.[steps.indexOf(step) + direction];
    if (other) return other;
    if (view === "end") return direction > 0 ? null : lastPlace;
    if (view === "start") return direction > 0 ? firstOf(views[1]) : null;
    return screens[direction > 0 ? "end" : "start"];
  }
  let lastPlace = null; // Where the reader came from to the last screen.

  function contents() {
    let parts = walks[view] ? walks[view].steps : [];
    if (view === "detailed") parts = places();
    toc.replaceChildren(
      ...parts.map((part) => {
        const link = make("a", { href: address(part), textContent: titleOf(part) });
        link.classList.toggle("background", "background" in part.dataset);
        return link;
      }),
    );
    toc.parentElement.classList.toggle("nocontents", !parts.length);
    mark(walks[view] ? step : current());
  }

  function mark(part) {
    for (const link of toc.children) {
      if (part && named(link.hash) === part) {
        if (!link.hasAttribute("aria-current")) {
          link.setAttribute("aria-current", "location");
          link.scrollIntoView({ block: "nearest" });
        }
      } else link.removeAttribute("aria-current");
    }
  }

  function paint() {
    const walk = walks[view];
    document.body.dataset.view = short ? "page" : view;
    document.body.classList.toggle("walking", Boolean(walk));
    for (const tab of tabs) {
      if (tab.dataset.view === view) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
      tab.href = address(firstOf(tab.dataset.view));
    }
    for (const [name, { root }] of Object.entries(walks)) root.hidden = name !== view;
    if (walk) {
      const at = walk.steps.indexOf(step);
      remembered[view] = at;
      for (const one of walk.steps) one.hidden = !whole && one !== step;
      count.textContent = whole
        ? `All ${walk.steps.length} steps`
        : `Step ${at + 1} of ${walk.steps.length}`;
      back.hidden = whole;
      next.textContent = whole || at === walk.steps.length - 1 ? "Finish" : "Next";
      wholeButton.textContent = whole ? "One step at a time" : "Show all steps";
    }
    contents();
    if (started && (walk || view === "detailed")) keepPlace(walk ? step : current());
    document.dispatchEvent(new CustomEvent("prg-view", { detail: view }));
  }

  // Shows a place in the guide, whatever view, fold or mode hides it now.
  function show(node, { block = "start", flash = false, focus = false, spot: lines = null } = {}) {
    prg.putBack();
    const name = viewOf(node);
    const target = node.closest(".step");
    if (name === "end" && view !== "end") lastPlace = step || asked || current();
    if (name !== view || (target && target !== step)) {
      view = name;
      step = target;
      if (whole && !target) prg.keepMode({ whole: (whole = false) });
      paint();
    }
    for (let up = node; up && up !== main; up = up.parentElement) {
      if (up.tagName === "DETAILS") up.open = true;
    }
    asked = target ? null : places().find((section) => section.contains(node)) || null;
    if (started && asked) {
      mark(asked);
      keepPlace(asked);
    }
    document.dispatchEvent(new CustomEvent("prg-show", { detail: node }));
    // The start of a view shows the top of the page.
    const top =
      (target === node && !whole) || node === places()[0] || (!short && node === screens[name]);
    const held = lines && document.getElementById(lines.id);
    if (held) {
      asked = null;
      if (held.matches("details")) held.open = true;
      settle(held, "start", lines.below);
    } else {
      settle(node === screens.start ? document.body : top ? main : node, top ? "start" : block);
    }
    if (focus) prg.focusOn(node);
    if (flash && !calm) {
      node.classList.remove("flash");
      void node.offsetWidth;
      node.classList.add("flash");
    }
  }

  prg.focusOn = (node) => {
    const heading = node.querySelector("h2, h4, summary, dt") || node;
    if (!heading.matches("summary, a, button")) heading.tabIndex = -1;
    heading.focus({ preventScroll: true });
  };

  // Diagrams and diffs arrive late and push the page down. Stay with the place until the
  // reader moves.
  let watching = null;
  function settle(node, block, below = 0) {
    watching?.disconnect();
    const go = () => {
      if (below) scrollTo(0, node.getBoundingClientRect().top + scrollY + below);
      else node.scrollIntoView({ block });
      askedAt = scrollY;
    };
    go();
    const mine = prg.onResize(() => watching === mine && go());
    watching = mine;
    watching.observe(main);
  }
  prg.release = () => {
    watching?.disconnect();
    watching = null;
  };
  for (const name of ["wheel", "touchstart", "pointerdown", "keydown"]) {
    const moved = (event) => {
      prg.release();
      // The arrow keys go on from the section that was asked for.
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") asked = null;
    };
    addEventListener(name, moved, { passive: true, capture: true });
  }

  // The lines at the top of the window, for this entry of the browser's history and for Detailed.
  // Focus mode shows one item, so a place in it says nothing about the page without it.
  let resting = 0;
  function keepSpot() {
    clearTimeout(resting);
    if (!started || document.body.classList.contains("focus")) return;
    const node = view === "detailed" ? current() : step || screens[view];
    if (!node) return;
    const here = { id: node.id, below: Math.round(-node.getBoundingClientRect().top) };
    if (view === "detailed") spot = here;
    history.replaceState({ spot: here }, "");
  }

  // Goes to a place and writes it in the address, so Back returns to where the reader was.
  function go(node, options = {}) {
    keepSpot();
    if (named(location.hash) !== node) history.pushState(null, "", address(node));
    show(node, options);
  }

  function move(direction) {
    if (view !== "detailed") {
      const target = whole ? screens.end : neighbour(direction);
      if (target) go(target, { focus: true });
      return;
    }
    const all = places();
    const target = all[all.indexOf(current()) + direction];
    if (target) go(target);
    else if (!short) go(screens[direction > 0 ? "end" : "start"], { focus: true });
  }

  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[href^='#']");
    if (!link || event.defaultPrevented) return;
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
    const node = named(link.hash);
    if (!node) return;
    event.preventDefault();
    const held = spot && document.getElementById(spot.id);
    if (link.dataset.view === "detailed" && view !== "detailed" && held) {
      go(held, { spot, focus: true });
      say(`${NAMES.detailed} view`);
      return;
    }
    const aside = link.closest("aside, .ways, .guidetitle, .go");
    if (!aside && prg.peek(link, node)) return;
    const block = aside || node.matches(".sec, .step, #start, #end") ? "start" : "center";
    go(node, { block, flash: !aside, focus: !link.closest("#toc") });
    if (aside && link.dataset.view) say(`${NAMES[link.dataset.view]} view`);
  });

  // The place is saved a moment after the reader stops moving. The first and the last screen are
  // no place to go on from.
  let saving = 0;
  function keepPlace(node) {
    if (!node?.id || !saved.onDisk || Object.values(screens).includes(node)) return;
    clearTimeout(saving);
    saving = setTimeout(() => {
      if (saved.place() !== address(node)) saved.change({ do: "place", place: address(node) });
    }, 700);
  }

  addEventListener("popstate", ({ state }) => {
    clearTimeout(resting);
    const node = named(location.hash) || (short ? null : screens.start);
    if (state?.spot) prg.leaveFocus();
    if (node) show(node, { spot: state?.spot });
  });
  document.addEventListener("keydown", (event) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    const busy = "textarea, input, select, [contenteditable], .popover, pre, .dview, dialog";
    if (event.target.closest(busy) || document.querySelector("dialog[open]")) return;
    if (document.body.classList.contains("focus")) return;
    event.preventDefault();
    move(event.key === "ArrowRight" ? 1 : -1);
  });

  // With all steps below each other, the reader is at the one at the top of the window.
  function followSteps() {
    const { steps } = walks[view];
    const at = steps.findLast((one) => one.getBoundingClientRect().top <= 90) || steps[0];
    if (at === step) return;
    step = at;
    remembered[view] = steps.indexOf(step);
    mark(step);
    keepPlace(step);
  }

  // In Detailed the contents mark the section under the top of the window.
  let waiting = false;
  addEventListener(
    "scroll",
    () => {
      if (waiting) return;
      waiting = true;
      requestAnimationFrame(() => {
        waiting = false;
        clearTimeout(resting);
        resting = setTimeout(keepSpot, 250);
        if (whole) followSteps();
        if (view !== "detailed") return;
        if (Math.abs(scrollY - askedAt) > 4) asked = null;
        mark(current());
        keepPlace(current());
      });
    },
    { passive: true },
  );

  // Where the reader stopped, in words. Null when they did not begin.
  function stopped() {
    const node = named(saved.place());
    if (!node || Object.values(screens).includes(node)) return null;
    const walk = walkOf(node);
    if (!walk) return { node, words: short ? titleOf(node) : `Detailed, ${titleOf(node)}` };
    const { steps } = walks[walk];
    const at = steps.indexOf(node.closest(".step")) + 1;
    return { node, words: `${NAMES[walk]}, step ${at} of ${steps.length}` };
  }

  Object.assign(prg, {
    show,
    go,
    keepSpot,
    sections,
    views,
    stopped,
    view: () => view,
    step: () => step,
  });

  prg.start = () => {
    // The browser only knows how far down the page was. Here the same lines come back, also when
    // an update, focus mode or a fold moved them.
    history.scrollRestoration = "manual";
    // An item can be gone after an update. Then the reader goes on in the part where it stood.
    const wanted = named(location.hash) || (location.hash.length > 1 ? stopped()?.node : null);
    whole = Boolean(prg.mode.whole && wanted?.closest(".step"));
    if (wanted && wanted !== screens.start) {
      show(wanted, {
        block: wanted.matches(".sec, .step") ? "start" : "center",
        spot: history.state?.spot,
      });
    } else {
      view = views[0];
      paint();
      scrollTo(0, 0);
    }
    started = true;
  };
})();
