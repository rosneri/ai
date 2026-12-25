// Diagrams: drawn when they can be seen first, the others while the page is idle. A light copy
// waits for the printer. A diagram that cannot be drawn shows its text.
(() => {
  const prg = window.prg;
  const { main, all, make, button, isDark, library, onEscape, putNear, say } = prg;
  const diagrams = all("pre.mermaid", main).map((host) => ({
    host,
    source: host.textContent,
    drawn: {},
  }));
  let mermaid = null;
  let number = 0;
  let chain = Promise.resolve();

  const themeNow = () => (isDark() ? "dark" : "default");
  const seen = (diagram) => diagram.host.getClientRects().length > 0;

  async function render(diagram, theme) {
    if (diagram.drawn[theme] !== undefined) return;
    mermaid.initialize({
      startOnLoad: false,
      theme,
      securityLevel: "strict",
      suppressErrorRendering: true,
      fontFamily: "system-ui, sans-serif",
      flowchart: { htmlLabels: true, padding: 14, wrappingWidth: 280, useMaxWidth: true },
      sequence: { wrap: true, width: 200, actorMargin: 60, useMaxWidth: true },
    });
    number += 1;
    try {
      diagram.drawn[theme] = (await mermaid.render(`diagram-${number}`, diagram.source)).svg;
    } catch (error) {
      console.warn("This diagram cannot be drawn:", error);
      diagram.drawn[theme] = "";
    }
  }

  function put(diagram, theme) {
    const { host, source } = diagram;
    const svg = diagram.drawn[theme];
    if (svg === undefined || diagram.shown === theme) return;
    diagram.shown = theme;
    host.classList.toggle("mm-ready", Boolean(svg));
    host.classList.toggle("mm-fail", !svg);
    if (svg) host.innerHTML = svg;
    else host.textContent = source;
    addActions(diagram);
  }

  // Mermaid draws one at a time. Later calls wait for earlier ones.
  function queue(wanted, theme, show) {
    chain = chain.then(async () => {
      for (const diagram of wanted()) {
        if (show && theme !== themeNow()) return;
        await render(diagram, theme);
        if (show) put(diagram, theme);
        else await new Promise((resolve) => setTimeout(resolve));
      }
    });
    return chain;
  }

  function draw() {
    if (!mermaid) return;
    const theme = themeNow();
    queue(() => diagrams.filter(seen), theme, true);
    queue(() => diagrams, theme, true);
    queue(() => diagrams, "default", false).then(tell);
  }

  // For finish.py, which opens the page to see whether every diagram can be drawn. Where nothing
  // could do that, the page says it itself.
  function tell() {
    const failed = diagrams.filter(({ host }) => host.classList.contains("mm-fail"));
    document.documentElement.dataset.prgDrawn = failed.length ? "some" : "all";
    if (main.dataset.drawn !== "unknown" || !failed.length || document.getElementById("undrawn"))
      return;
    const count = failed.length === 1 ? "1 diagram" : `${failed.length} diagrams`;
    const text = `${count} cannot be drawn. The guide shows the text instead.`;
    let box = document.getElementById("gaps");
    if (!box) {
      box = make("div", { className: "gaps", id: "gaps" });
      box.append(make("b", { textContent: "This guide is not complete." }), " What failed:");
      box.append(make("ul", { className: "pts" }));
      prg.header().after(box);
    }
    box.querySelector("ul").append(make("li", { id: "undrawn", textContent: text }));
  }

  // Everything the printer needs, for the Print button and Ctrl+P.
  prg.paperReady = () => (mermaid ? queue(() => diagrams, "default", false) : Promise.resolve());

  document.addEventListener("prg-view", draw);
  document.addEventListener("prg-theme", draw);
  document.addEventListener("prg-paper", (event) => {
    const theme = event.detail ? "default" : themeNow();
    for (const diagram of diagrams) put(diagram, theme);
  });

  if (diagrams.length) {
    library("mermaid-11.17.2.min.js").then(
      () => {
        mermaid = window.mermaid;
        draw();
      },
      () => {
        for (const { host } of diagrams) host.classList.add("mm-fail");
        say("The diagrams show as text, because the drawing library is not next to this guide.");
      },
    );
  }

  // A row of the impact table or a .jump line names a box in a diagram: by its Mermaid id, or by
  // the text on it. The box and a small button next to it open the links of that line.
  const nameIn = (line) =>
    line.matches("tr") ? prg.titleOf(line) : line.querySelector("b")?.textContent || "";
  const squash = (text) => text.replace(/\s+/g, "");

  function boxOf(svg, { node, label }) {
    if (node) {
      const id = new RegExp(`flowchart-${node.replace(/[^\w-]/g, "\\$&")}-\\d+$`);
      const box = all("g.node", svg).find((one) => id.test(one.id));
      if (box) return box;
    }
    const wanted = squash(label || node || "");
    const texts = all("text, foreignObject, .nodeLabel", svg).filter(
      (one) => wanted && squash(one.textContent) === wanted,
    );
    const top = (one) => one.getBoundingClientRect().top;
    const text = texts.toSorted((a, b) => top(a) - top(b))[0];
    if (!text || text.tagName !== "text") return text;
    const inside = text.getBoundingClientRect();
    const x = inside.left + inside.width / 2;
    const y = inside.top + inside.height / 2;
    const around = all("rect", svg)
      .map((rect) => ({ rect, at: rect.getBoundingClientRect() }))
      .filter(({ at }) => at.left <= x && at.right >= x && at.top <= y && at.bottom >= y)
      .toSorted((a, b) => a.at.width * a.at.height - b.at.width * b.at.height);
    return around[0]?.rect || text;
  }

  let popover = null;
  let opener = null;
  function close() {
    if (!popover) return false;
    popover.remove();
    popover = null;
    opener.setAttribute("aria-expanded", "false");
    return true;
  }
  onEscape(() => {
    const was = close();
    if (was) opener.focus();
    return was;
  });

  function open(line, by) {
    const again = popover && opener === by;
    close();
    if (again) return;
    opener = by;
    const title = nameIn(line);
    const wrong = line.querySelector("ul.wrong, td:nth-child(5) ul")?.cloneNode(true);
    const links = all("a.btn", line).map((link) => link.cloneNode(true));
    popover = make("div", { className: "popover", role: "dialog", ariaLabel: title });
    popover.append(make("b", { textContent: title }), ...(wrong ? [wrong] : []), ...links);
    popover.addEventListener("click", (event) => {
      if (event.target.closest("a")) setTimeout(close);
    });
    document.body.append(popover);
    putNear(popover, by.getBoundingClientRect());
    by.setAttribute("aria-expanded", "true");
    links[0]?.focus();
  }
  document.addEventListener("click", (event) => {
    if (popover && !popover.contains(event.target) && !event.target.closest(".nodeact, .hasact"))
      close();
  });

  function place(diagram) {
    const { host, actions = [] } = diagram;
    if (!seen(diagram)) return;
    const frame = host.getBoundingClientRect();
    for (const { act, box } of actions) {
      // Outside the box's top right corner, never over its label.
      const at = box.getBoundingClientRect();
      const fits = at.right - frame.left + host.scrollLeft + 33 <= host.clientWidth;
      const left = fits ? at.right - frame.left + host.scrollLeft + 3 : host.clientWidth - 30;
      act.style.left = `${left}px`;
      act.style.top = `${Math.max(2, at.top - frame.top + host.scrollTop - (fits ? 9 : 22))}px`;
    }
  }
  const resized = new ResizeObserver((entries) => {
    for (const { target } of entries) {
      const diagram = diagrams.find((one) => one.host === target);
      // Boxes are found by their place, so a hidden diagram gets its buttons when it shows.
      if (diagram.actions) place(diagram);
      else addActions(diagram);
    }
  });

  function addActions(diagram) {
    const { host } = diagram;
    delete diagram.actions;
    resized.observe(host);
    const svg = host.querySelector("svg");
    if (!svg || !seen(diagram)) return;
    const section = host.closest("details.sec");
    diagram.actions = [];
    for (const line of section ? all("[data-node], [data-label]", section) : []) {
      const box = boxOf(svg, line.dataset);
      if (!box) continue;
      const name = nameIn(line) || "this box";
      const act = button("⋯", () => open(line, act), {
        className: "nodeact",
        title: `Links for ${name}`,
      });
      act.ariaLabel = act.title;
      act.setAttribute("aria-expanded", "false");
      box.classList.add("hasact");
      box.addEventListener("click", () => open(line, act));
      host.append(act);
      if (line.matches(".jump")) line.classList.add("done");
      diagram.actions.push({ act, box });
    }
    place(diagram);
  }
})();
