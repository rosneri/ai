// What the other parts of the page share.
window.prg = (() => {
  const main = document.querySelector("main");
  const all = (query, root = document) => [...root.querySelectorAll(query)];

  function make(tag, { data, ...values } = {}, ...children) {
    const node = Object.assign(document.createElement(tag), values);
    Object.assign(node.dataset, data);
    node.append(...children.filter((child) => child !== null && child !== undefined));
    return node;
  }

  const button = (text, onclick, more = {}) =>
    make("button", { type: "button", textContent: text, onclick, ...more });

  // Storage can be off, full or shared with another tab. The page works without it.
  const store = {
    get(key, otherwise = null) {
      try {
        const value = localStorage.getItem(key);
        return value === null ? otherwise : value;
      } catch {
        return otherwise;
      }
    },
    set(key, value) {
      try {
        localStorage.setItem(key, value);
        return true;
      } catch {
        return false;
      }
    },
    remove(key) {
      try {
        localStorage.removeItem(key);
      } catch {
        // Nothing was kept.
      }
    },
    keys(start) {
      try {
        return Object.keys(localStorage).filter((key) => key.startsWith(start));
      } catch {
        return [];
      }
    },
  };

  // Two tabs with the same guide keep what is not saved yet apart. A reload stays the same tab.
  function tabName() {
    const fresh = Math.random().toString(36).slice(2, 8);
    try {
      const name = sessionStorage.getItem("prg-tab") || fresh;
      sessionStorage.setItem("prg-tab", name);
      return name;
    } catch {
      return fresh;
    }
  }
  const tab = tabName();
  // What this tab keeps under a name, or what a closed tab left there.
  function keeper(name) {
    const own = `${name}:${tab}`;
    const others = () => store.keys(name).filter((key) => key !== own);
    return {
      set: (value) => (value === null ? store.remove(own) : store.set(own, JSON.stringify(value))),
      // Every kept value, this tab's first. From now on they are this tab's.
      take() {
        const values = [];
        for (const key of [own, ...others()]) {
          try {
            const value = JSON.parse(store.get(key));
            if (value) values.push(value);
          } catch {
            // Damaged. There is nothing to bring back.
          }
          if (key !== own) store.remove(key);
        }
        return values;
      },
    };
  }

  // How the reader looks at the guide now: all steps, focus mode. A reload keeps it, also the one
  // after an update.
  const MODE = `prg-mode:${location.pathname}`;
  let mode = {};
  try {
    const again = performance.getEntriesByType("navigation")[0]?.type === "reload";
    if (again) mode = JSON.parse(sessionStorage.getItem(MODE)) || {};
  } catch {
    // Then it starts as always.
  }
  function keepMode(change) {
    mode = { ...mode, ...change };
    try {
      sessionStorage.setItem(MODE, JSON.stringify(mode));
    } catch {
      // It holds until the next reload.
    }
  }

  // Tells what happened. With seen, the text also shows on the page for a moment.
  const status = make("div", { className: "sr-only", role: "status" });
  document.body.append(status);
  let hiding = 0;
  function say(text, { seen = false } = {}) {
    clearTimeout(hiding);
    status.className = seen ? "notice" : "sr-only";
    status.textContent = "";
    setTimeout(() => {
      status.textContent = text;
    }, 50);
    if (seen) {
      hiding = setTimeout(() => {
        status.className = "sr-only";
      }, 6000);
    }
  }

  // Escape closes one thing at a time: the last that opened. A closer returns whether it was open.
  const closers = [];
  const onEscape = (close, { last = false } = {}) =>
    last ? closers.push(close) : closers.unshift(close);
  document.addEventListener("keydown", (event) => {
    // The browser itself closes a dialog.
    if (event.key !== "Escape" || document.querySelector("dialog[open]")) return;
    if (closers.some((close) => close())) event.preventDefault();
  });

  // Tells when a part gets another size. A moment later, because what reacts can change sizes too,
  // and Safari calls that an error.
  const onResize = (react) =>
    new ResizeObserver((entries) => requestAnimationFrame(() => react(entries)));

  // Puts a box under its anchor, or above it when there is no room below.
  function putNear(box, anchor) {
    const gap = 6;
    const { width, height } = box.getBoundingClientRect();
    const right = document.documentElement.clientWidth - width - 8;
    const below = anchor.bottom + gap;
    const above = anchor.top - gap - height;
    const top = below + height <= innerHeight - 8 || above < 8 ? below : above;
    box.style.left = `${Math.max(8, Math.min(anchor.left, right)) + scrollX}px`;
    box.style.top = `${Math.max(8, Math.min(top, innerHeight - height - 8)) + scrollY}px`;
  }

  // The tool's libraries. Nothing is loaded from the internet. Without a library the page shows
  // plain code and the text of the diagrams.
  const library = (name) =>
    new Promise((resolve, reject) => {
      // A copy to send holds them as data.
      const held = document.querySelector(`script[data-library="${name}"]`);
      if (held) {
        document.head.append(make("script", { textContent: JSON.parse(held.textContent) }));
        resolve();
        return;
      }
      const script = make("script", { onload: resolve, onerror: reject });
      script.src = document.documentElement.dataset.prgLib + name;
      document.head.append(script);
    });

  // Copies the text and says so on the button for a moment.
  async function copy(text, on) {
    let done = false;
    try {
      await navigator.clipboard.writeText(text);
      done = true;
    } catch {
      const area = make("textarea", { value: text, className: "sr-only" });
      document.body.append(area);
      area.select();
      done = document.execCommand("copy");
      area.remove();
    }
    if (on) {
      const label = on.textContent;
      on.textContent = done ? "Copied" : "Could not copy";
      setTimeout(() => {
        if (on.isConnected) on.textContent = label;
      }, 1600);
    }
    say(done ? "Copied" : "Could not copy");
    return done;
  }

  const plain = (text) => text.replace(/\s+/g, " ").trim();

  // The name of a card, row, step or section, without its importance chip.
  function titleOf(node) {
    let named = node;
    if (node.matches(".card")) named = node.querySelector("h4") || node;
    else if (node.matches("tr")) named = node.cells[0].querySelector("summary") || node.cells[0];
    else if (node.matches(".step")) named = node.querySelector("h2") || node;
    else if (node.matches("details.sec")) named = node.querySelector("summary");
    else if (node.id === "start") return "First screen";
    else if (node.id === "end") return "What is open";
    const copyOfName = named.cloneNode(true);
    all(".chip, .how, .who, .filesize, .marks, .nth", copyOfName).forEach((extra) =>
      extra.remove(),
    );
    return plain(copyOfName.textContent).slice(0, 160);
  }

  // The last line of the header. What the page has to say first stands under it.
  const header = () =>
    all(":scope > :is(.covers, .meta, h1, .guard)", main).at(-1) || main.firstElementChild;

  const slug = (text) =>
    text
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 60);

  // A copy to send is for reading: it has no marks, questions or notes.
  const isCopy = "copy" in main.dataset;
  if (isCopy) document.getElementById("askopen").remove();

  const isDark = () => document.documentElement.dataset.theme !== "light";

  return {
    main,
    all,
    make,
    button,
    store,
    keeper,
    mode: { ...mode },
    keepMode,
    say,
    onEscape,
    onResize,
    putNear,
    library,
    copy,
    plain,
    titleOf,
    header,
    slug,
    isDark,
    isCopy,
    page: location.pathname,
  };
})();
