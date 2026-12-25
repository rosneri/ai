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

  // The pictures use the page's own colors, and the classes that a review can use mean the same in
  // every guide: how risky, and what the pull request adds or changes.
  const COLORS = {
    dark: {
      back: "#161b22",
      box: "#21262d",
      line: "#6e7681",
      text: "#e6edf3",
      quiet: "#9aa4ae",
      risk: "#ffa657",
      high: "#5a2d0c",
      medium: "#33251a",
      added: "#3d444d",
    },
    default: {
      back: "#f6f8fa",
      box: "#ffffff",
      line: "#8c959f",
      text: "#1f2328",
      quiet: "#57606a",
      risk: "#b54708",
      high: "#ffd8a8",
      medium: "#fff4e6",
      added: "#d8dee4",
    },
  };
  const CLASSES = {
    high: ({ high, risk, text }) => `fill:${high},stroke:${risk},stroke-width:3px,color:${text}`,
    medium: ({ medium, risk, text }) => `fill:${medium},stroke:${risk},color:${text}`,
    low: ({ box, line, text }) => `fill:${box},stroke:${line},color:${text}`,
    changed: ({ text }) => `stroke:${text},stroke-width:3px`,
    added: ({ added, text }) => `fill:${added},stroke:${text},stroke-width:3px,color:${text}`,
  };
  const MEANING = {
    high: "High risk",
    medium: "Medium risk",
    changed: "Changed in this PR",
    added: "New in this PR",
  };
  const OWN = Object.keys(CLASSES).join("|");
  const usedIn = (source) =>
    Object.keys(CLASSES).filter((name) =>
      new RegExp(`:::(?:[\\w-]+,)*${name}\\b|^\\s*class [^\\n]* ${name}\\s*;?$`, "m").test(source),
    );
  function dressed(source, theme) {
    const used = usedIn(source);
    if (!used.length) return source;
    const bare = source.replace(new RegExp(`^\\s*classDef (?:${OWN})\\b.*$\\n?`, "gm"), "");
    const rules = used.map((name) => `classDef ${name} ${CLASSES[name](COLORS[theme])}`);
    return `${bare.trimEnd()}\n${rules.join("\n")}`;
  }
  function looks(theme) {
    const { back, box, line, text, quiet, risk, medium } = COLORS[theme];
    return {
      darkMode: theme === "dark",
      background: back,
      primaryColor: box,
      primaryBorderColor: line,
      primaryTextColor: text,
      secondaryColor: box,
      secondaryBorderColor: line,
      secondaryTextColor: text,
      tertiaryColor: back,
      tertiaryBorderColor: line,
      tertiaryTextColor: text,
      lineColor: quiet,
      textColor: text,
      mainBkg: box,
      nodeBorder: line,
      clusterBkg: back,
      clusterBorder: line,
      edgeLabelBackground: back,
      titleColor: text,
      noteBkgColor: medium,
      noteBorderColor: risk,
      noteTextColor: text,
      actorBkg: box,
      actorBorder: line,
      actorTextColor: text,
      actorLineColor: line,
      signalColor: quiet,
      signalTextColor: text,
      labelBoxBkgColor: box,
      labelBoxBorderColor: line,
      labelTextColor: text,
      loopTextColor: text,
      activationBkgColor: line,
      activationBorderColor: line,
      sequenceNumberColor: back,
      attributeBackgroundColorOdd: box,
      attributeBackgroundColorEven: back,
      fontSize: "14px",
    };
  }
  const seen = (diagram) => diagram.host.getClientRects().length > 0;

  async function render(diagram, theme) {
    if (diagram.drawn[theme] !== undefined) return;
    mermaid.initialize({
      startOnLoad: false,
      theme: "base",
      themeVariables: looks(theme),
      securityLevel: "strict",
      suppressErrorRendering: true,
      fontFamily: "system-ui, sans-serif",
      flowchart: { htmlLabels: true, padding: 14, wrappingWidth: 280, useMaxWidth: true },
      sequence: { wrap: true, width: 200, actorMargin: 60, useMaxWidth: true },
    });
    diagram.drawn[theme] = "";
    // As written, when it cannot be drawn with the colors of the page.
    for (const source of new Set([dressed(diagram.source, theme), diagram.source])) {
      number += 1;
      try {
        diagram.drawn[theme] = (await mermaid.render(`diagram-${number}`, source)).svg;
        return;
      } catch (error) {
        console.warn("This diagram cannot be drawn:", error);
      }
    }
  }

  const nameOf = ({ host }) => {
    const caption = host.closest("figure")?.querySelector("figcaption")?.textContent;
    const around = host.closest(".card, .step, details.sec");
    return prg.plain(caption || `Diagram: ${around ? prg.titleOf(around) : "the change"}`);
  };

  // Under a picture: what its colors mean, and a button that shows it large.
  function addKey(diagram) {
    if (diagram.key) return;
    const used = usedIn(diagram.source).filter((name) => name in MEANING);
    const open = button("Enlarge", () => enlarge(diagram), { className: "enlarge" });
    open.ariaLabel = `Enlarge: ${nameOf(diagram)}`;
    diagram.key = make(
      "div",
      { className: "key" },
      ...used.map((name) => make("span", { className: `k-${name}`, textContent: MEANING[name] })),
      open,
    );
    diagram.host.after(diagram.key);
  }

  // A picture that is too wide keeps letters that can be read, and scrolls. The button shows it large.
  function fit({ host }) {
    const svg = host.querySelector("svg");
    const wide = svg?.viewBox.baseVal?.width;
    if (!wide || !host.clientWidth) return;
    const small = host.clientWidth < wide * 0.75;
    svg.style.minWidth = small ? `${Math.round(wide * 0.75)}px` : "";
    host.classList.toggle("wide", small);
    if (small) host.tabIndex = 0;
    else host.removeAttribute("tabindex");
  }

  const large = make("dialog", { id: "large", ariaLabel: "Diagram" });
  document.body.append(large);
  function enlarge(diagram) {
    const svg = diagram.host.querySelector("svg").cloneNode(true);
    const { width } = svg.viewBox.baseVal;
    const room = make("div", { className: "room", tabIndex: 0 }, svg);
    let scale = 1;
    const zoom = (by) => {
      scale = Math.max(0.25, Math.min(4, by ? scale * by : (room.clientWidth - 24) / width));
      svg.style.cssText = `width:${Math.round(width * scale)}px;max-width:none;height:auto`;
    };
    const bar = make(
      "div",
      { className: "row" },
      make("b", { textContent: nameOf(diagram) }),
      button("Smaller", () => zoom(1 / 1.25)),
      button("Larger", () => zoom(1.25)),
      button("Fit", () => zoom(0)),
      button("Close", () => large.close()),
    );
    large.replaceChildren(bar, room);
    large.showModal();
    zoom(0);
    if (scale > 1.6) zoom(1.6 / scale);
  }

  function put(diagram, theme) {
    const { host, source } = diagram;
    const svg = diagram.drawn[theme];
    if (svg === undefined || diagram.shown === theme) return;
    diagram.shown = theme;
    host.classList.toggle("mm-ready", Boolean(svg));
    host.classList.toggle("mm-fail", !svg);
    if (svg) {
      host.innerHTML = svg;
      host.querySelector("svg").setAttribute("aria-label", nameOf(diagram));
      addKey(diagram);
      fit(diagram);
    } else host.textContent = source;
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
  document.addEventListener("prg-peek", draw);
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
    const links = all("a.btn, a.opens", line).map((link) => link.cloneNode(true));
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
    fit(diagram);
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
