// The controls around the review: focus mode, fold, theme, size bar and print.
(() => {
  const prg = window.prg;
  const { main, all, make, button, store, isDark, onEscape, titleOf } = prg;
  const root = document.documentElement;
  const byId = (id) => document.getElementById(id);

  // Focus mode: one item at a time through Detailed.
  const focusButton = byId("focusbtn");
  const place = make("span", { className: "pos" });
  const what = make("span", { className: "what" });
  const previous = button("Previous", () => step(-1));
  const next = button("Next", () => step(1));
  const bar = make(
    "nav",
    { id: "focusbar", ariaLabel: "Focus mode", hidden: true },
    previous,
    place,
    what,
    next,
    button("Exit focus", () => leave()),
  );
  document.body.append(bar);
  let stops = [];
  let at = 0;

  function stopsIn(section) {
    if (section.id === "why") return [section];
    if (section.id === "impact") return [section, ...all(":scope > table tr[id]", section)];
    const cards = all(":scope > .card[id]", section);
    return cards.length ? cards : [section];
  }

  function paint() {
    const stop = stops[at];
    const section = stop.closest("details.sec");
    for (const node of all(".focus-sec, .focus-cur, .fi", main)) {
      node.classList.remove("focus-sec", "focus-cur", "fi");
    }
    section.classList.add("focus-sec");
    if (stop !== section) {
      stops
        .filter((one) => one !== section && section.contains(one))
        .forEach((one) => one.classList.add("fi"));
      stop.classList.add("focus-cur");
    }
    place.textContent = `${at + 1} of ${stops.length}`;
    what.textContent = titleOf(section) + (stop === section ? "" : ` · ${titleOf(stop)}`);
    prg.keepMode({ focus: stop.id, number: at });
    previous.disabled = at === 0;
    next.disabled = at === stops.length - 1;
  }

  prg.leaveFocus = () => leave();
  const focused = () => document.body.classList.contains("focus");

  function enter(from = "", number = 0) {
    stops = prg.sections().flatMap(stopsIn);
    if (!stops.length) return;
    prg.keepSpot();
    document.body.classList.add("focus");
    bar.hidden = false;
    focusButton.textContent = "Exit focus";
    at = stops.findIndex((stop) => stop.id === from);
    if (at < 0) at = Math.min(number, stops.length - 1); // It is gone after an update.
    paint();
    prg.go(stops[at]);
  }
  function leave() {
    if (!focused()) return false;
    document.body.classList.remove("focus");
    bar.hidden = true;
    prg.keepMode({ focus: "" });
    focusButton.textContent = "Focus mode";
    const stop = stops[at];
    for (const node of all(".focus-sec, .focus-cur, .fi", main)) {
      node.classList.remove("focus-sec", "focus-cur", "fi");
    }
    if (prg.view() === "detailed") stop.scrollIntoView({ block: "center" });
    return true;
  }
  function step(direction) {
    const stop = stops[at + direction];
    if (stop) prg.go(stop, { block: stop.matches("details.sec") ? "start" : "center" });
  }

  focusButton.onclick = () => (focused() ? leave() : enter());
  onEscape(leave, { last: true }); // What opens in focus mode closes before it.
  // Every way to move, the contents and links included, moves the focus too.
  document.addEventListener("prg-show", ({ detail: node }) => {
    if (!focused()) return;
    const exact = stops.findIndex(
      (stop) => stop === node || (!stop.matches("details.sec") && stop.contains(node)),
    );
    const inside = stops.findIndex((stop) => stop.contains(node) || node.contains(stop));
    if (exact < 0 && inside < 0) leave();
    else {
      at = exact < 0 ? inside : exact;
      paint();
    }
  });
  document.addEventListener("prg-view", ({ detail: view }) => {
    if (view !== "detailed") leave();
  });
  const MOVES = { ArrowRight: 1, ArrowDown: 1, j: 1, ArrowLeft: -1, ArrowUp: -1, k: -1 };
  document.addEventListener("keydown", (event) => {
    if (document.querySelector("dialog[open]")) return;
    if (!focused() || !(event.key in MOVES) || event.altKey || event.ctrlKey || event.metaKey)
      return;
    if (event.target.closest("textarea, input, .popover, .ask-ui")) return;
    event.preventDefault();
    step(MOVES[event.key]);
  });

  // The contents, where they stand above the guide instead of beside it.
  const tocFold = byId("tocfold");
  tocFold.onclick = () => {
    const open = !document.body.classList.contains("showtoc");
    document.body.classList.toggle("showtoc", open);
    tocFold.setAttribute("aria-expanded", open);
  };
  byId("toc").addEventListener("click", () => {
    if (document.body.classList.contains("showtoc")) tocFold.click();
  });

  // Fold.
  const fold = byId("fold");
  const anyOpen = () => prg.sections().some((section) => section.open);
  const nameFold = () => {
    fold.textContent = anyOpen() ? "Fold all" : "Open all";
  };
  fold.onclick = () => {
    const open = !anyOpen();
    for (const section of prg.sections()) section.open = open;
  };
  for (const section of prg.sections()) section.addEventListener("toggle", nameFold);

  // Theme: the computer's until the reader chooses.
  const theme = byId("theme");
  const nameTheme = () => {
    theme.textContent = isDark() ? "Light mode" : "Dark mode";
  };
  theme.onclick = () => {
    root.dataset.theme = isDark() ? "light" : "dark";
    store.set("prg-theme", root.dataset.theme);
    document.dispatchEvent(new CustomEvent("prg-theme"));
  };
  document.addEventListener("prg-theme", nameTheme);
  nameTheme();

  // Print: light, everything open, all steps. Afterwards the page is as it was.
  let opened = null;
  let scrolled = 0;
  addEventListener("beforeprint", () => {
    if (opened) return;
    scrolled = scrollY;
    opened = all("details:not([open])", main);
    for (const part of opened) part.open = true;
    document.dispatchEvent(new CustomEvent("prg-paper", { detail: true }));
  });
  addEventListener("afterprint", () => {
    for (const part of opened || []) part.open = false;
    opened = null;
    document.dispatchEvent(new CustomEvent("prg-paper", { detail: false }));
    scrollTo(0, scrolled);
  });
  async function toPaper() {
    await prg.paperReady();
    print();
  }
  byId("print").onclick = toPaper;
  document.addEventListener("keydown", (event) => {
    if (event.key.toLowerCase() !== "p" || !(event.ctrlKey || event.metaKey) || event.shiftKey)
      return;
    event.preventDefault();
    toPaper();
  });

  byId("toolversion").textContent = `PR guide ${root.dataset.prgVersion}`;
  prg.startEnd();
  prg.startFirst();
  prg.start();
  if (prg.mode.focus && prg.view() === "detailed") enter(prg.mode.focus, prg.mode.number);
})();
