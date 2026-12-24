// Code: colors, copy buttons, and diffs that show one or two columns.
(() => {
  const { main, all, make, button, store, copy, isDark, library } = window.prg;
  const VIEW = "prg-diff";
  const HEADER = /^(diff --git|index |--- |\+\+\+ |new file|deleted file|similarity|rename )/;
  const toggleAll = document.getElementById("diffview");
  const diffs = [];
  const snippets = [];

  // The code as it is after the change. A diff that only removes gives the removed code.
  function codeIn(patch) {
    const lines = patch.split("\n").filter((line) => !HEADER.test(line) && !/^(@@|\\ )/.test(line));
    const after = lines.filter((line) => line[0] !== "-");
    const chosen = lines.some((line) => line[0] === "+") ? after : lines;
    return chosen.map((line) => line.replace(/^[+\- ]/, "")).join("\n");
  }

  function wrapOf(pre) {
    const parent = pre.parentElement;
    if (parent.classList.contains("snipwrap")) return parent;
    const wrap = make("div", { className: "snipwrap" });
    pre.before(wrap);
    wrap.append(pre);
    return wrap;
  }

  for (const code of all("pre.snip code", main)) {
    const text = code.textContent;
    const pre = code.closest("pre");
    const wrap = wrapOf(pre);
    const isDiff = code.dataset.lang === "diff";
    const tools = make("div", { className: "codetools" });
    wrap.append(tools);
    if (isDiff) {
      // Shown until the diff view is there, and when it cannot load.
      code.replaceChildren(
        ...text.split("\n").map((line) => {
          const kind = HEADER.test(line) || line.startsWith("@@") ? "" : line[0];
          const className = kind === "+" ? "l-add" : kind === "-" ? "l-del" : "";
          return make("span", { className, textContent: `${line}\n` });
        }),
      );
      const file = code.dataset.file || "file";
      const patch = /^(diff --git|--- )/m.test(text)
        ? text
        : `--- a/${file}\n+++ b/${file}\n${text}`;
      const host = make("div", { className: "dview", hidden: true });
      wrap.append(host);
      const diff = { pre, host, patch, own: "" };
      diff.toggle = button("Split", () => {
        diff.own = columns(diff) === "split" ? "unified" : "split";
        draw(diff);
      });
      diff.toggle.hidden = true;
      tools.append(diff.toggle);
      diffs.push(diff);
    } else snippets.push({ code, text });
    const copied = isDiff ? codeIn(text) : text;
    tools.append(
      button("Copy", (event) => copy(copied, event.currentTarget), {
        title: isDiff ? "Copy the code as it is after the change" : "Copy the code",
      }),
    );
  }

  let ready = false;
  let everywhere = store.get(VIEW) === "split" ? "split" : "unified";
  const columns = (diff) => diff.own || everywhere;

  function draw(diff, paper = false) {
    if (!ready) return;
    const view = paper ? "unified" : columns(diff);
    diff.host.replaceChildren();
    new window.Diff2HtmlUI(
      diff.host,
      diff.patch,
      {
        drawFileList: false,
        outputFormat: view === "split" ? "side-by-side" : "line-by-line",
        matching: "lines",
        highlight: Boolean(window.hljs),
        colorScheme: isDark() && !paper ? "dark" : "light",
      },
      window.hljs,
    ).draw();
    diff.host.hidden = false;
    diff.pre.hidden = true;
    diff.toggle.hidden = false;
    diff.toggle.textContent = view === "split" ? "Unified" : "Split";
  }

  function drawAll(paper = false) {
    diffs.forEach((diff) => draw(diff, paper));
    toggleAll.hidden = !ready;
    toggleAll.textContent = everywhere === "split" ? "Unified diffs" : "Split diffs";
  }

  toggleAll.onclick = () => {
    everywhere = everywhere === "split" ? "unified" : "split";
    store.set(VIEW, everywhere);
    for (const diff of diffs) diff.own = "";
    drawAll();
  };
  document.addEventListener("prg-theme", () => drawAll());
  document.addEventListener("prg-paper", (event) => drawAll(event.detail));

  async function start() {
    if (!diffs.length && !snippets.length) return;
    await library("highlight-11.13.0.min.js").catch(() => {});
    for (const { code, text } of snippets) {
      const language = code.dataset.lang;
      if (!window.hljs?.getLanguage(language)) continue;
      code.innerHTML = window.hljs.highlight(text, { language, ignoreIllegals: true }).value;
    }
    if (!diffs.length) return;
    await library("diff2html-3.8.24.min.js");
    ready = true;
    drawAll();
  }
  start().catch(() => {});

  // Long names in tables break after a dot, colon, slash or underscore, and inside only when long.
  for (const code of all("td code, th code", main)) {
    if (code.closest("pre")) continue;
    const parts = code.textContent
      .split(/(?<=[._:/])/)
      .flatMap((part) => (part.length > 16 ? part.split(/(?<=[a-z0-9])(?=[A-Z])/) : [part]));
    code.replaceChildren(...parts.flatMap((part, at) => (at ? [make("wbr"), part] : [part])));
  }
})();
