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
  };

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
  const onEscape = (close) => closers.unshift(close);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && closers.some((close) => close())) event.preventDefault();
  });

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
    else if (node.matches("tr")) named = node.cells[0];
    else if (node.matches(".step")) named = node.querySelector("h2") || node;
    else if (node.matches("details.sec")) named = node.querySelector("summary");
    const copyOfName = named.cloneNode(true);
    all(".chip", copyOfName).forEach((chip) => chip.remove());
    return plain(copyOfName.textContent).slice(0, 160);
  }

  const slug = (text) =>
    text
      .toLowerCase()
      .replace(/[^\p{L}\p{N}]+/gu, "-")
      .replace(/^-|-$/g, "")
      .slice(0, 60);

  const isDark = () => document.documentElement.dataset.theme !== "light";

  return {
    main,
    all,
    make,
    button,
    store,
    say,
    onEscape,
    putNear,
    library,
    copy,
    plain,
    titleOf,
    slug,
    isDark,
    page: location.pathname,
  };
})();
