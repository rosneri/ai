// Added by serve.py to the list and to every guide it shows. A guide's file never contains it.
(function () {
  if (window.prgLive) return;
  window.prgLive = true;

  const data = document.currentScript.dataset;
  let stamp = data.stamp;
  let pending = "";
  let misses = 0;
  let stopped = false;
  let behind = false;
  let lastUse = 0;

  function make(tag, text, parent) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (parent) parent.appendChild(node);
    return node;
  }

  const style = make("style", "", document.head);
  style.textContent =
    ".prg-live{position:fixed;left:16px;right:16px;bottom:16px;z-index:100;max-width:760px;margin:0 auto;" +
    "padding:12px 14px;border:1px solid var(--accent,#58a6ff);border-radius:10px;" +
    "background:var(--card,#161b22);color:var(--fg,#e6edf3);font:14px/1.5 system-ui,sans-serif;" +
    "box-shadow:0 8px 30px rgba(0,0,0,.35)}" +
    ".prg-live[hidden]{display:none}.prg-live p{margin:0 0 8px}" +
    ".prg-live code{display:block;margin:0 0 8px;padding:8px;border:1px solid var(--line,#30363d);" +
    "border-radius:6px;font:12px/1.4 ui-monospace,Menlo,monospace;overflow-wrap:anywhere;user-select:all}" +
    ".prg-live button{font:inherit;color:inherit;background:transparent;border:1px solid var(--line,#30363d);" +
    "border-radius:8px;margin-right:8px;padding:5px 10px;cursor:pointer}.prg-live button:hover{border-color:var(--accent,#58a6ff)}" +
    "@media print{.prg-live{display:none}}";
  const bar = make("div", "", document.body);
  bar.className = "prg-live";
  bar.setAttribute("role", "status");
  bar.hidden = true;

  function say(text, command, label, action) {
    bar.textContent = "";
    make("p", text, bar);
    if (command) make("code", command, bar);
    if (label) make("button", label, bar).addEventListener("click", action);
    make("button", "Hide", bar).addEventListener("click", function () {
      bar.hidden = true;
    });
    bar.hidden = false;
  }

  function copy() {
    const button = this;
    const picked = document.createRange();
    picked.selectNodeContents(bar.querySelector("code"));
    getSelection().removeAllRanges();
    getSelection().addRange(picked);
    if (document.execCommand("copy")) button.textContent = "Copied";
  }

  // Whether a reload would lose text the reader typed.
  function typing() {
    return Array.from(
      document.querySelectorAll("textarea:not([data-kept]), [contenteditable=true]"),
    ).some(function (field) {
      return field.getClientRects().length && (field.value || field.textContent || "").trim();
    });
  }

  function showStopped() {
    stopped = true;
    say(
      (data.guide
        ? "The review list has stopped. This guide stays readable and keeps what you typed."
        : "The review list has stopped.") +
        " To start it again, run this in a terminal or ask Claude to:",
      data.restart,
      "Copy the command",
      copy,
    );
  }

  function changed() {
    if (!data.guide) {
      document.dispatchEvent(new Event("prg-list-changed"));
    } else if (typing()) {
      behind = true;
      say(
        "This guide was updated. What you typed stays until you show the new version.",
        "",
        "Show the new version",
        function () {
          location.reload();
        },
      );
    } else {
      location.reload();
    }
  }

  function check() {
    return fetch(data.now, { cache: "no-store" })
      .then(function (res) {
        return res.json();
      })
      .then(function (answer) {
        misses = 0;
        if (data.guide) {
          document.dispatchEvent(new CustomEvent("prg-now", { detail: answer.saved || "" }));
        }
        if (stopped) {
          stopped = false;
          bar.hidden = true;
          if (behind) changed();
        }
        if (!answer.stamp || answer.stamp === stamp) {
          pending = "";
        } else if (answer.stamp === pending) {
          // Seen twice, so the file is no longer being written.
          stamp = answer.stamp;
          changed();
        } else {
          pending = answer.stamp;
        }
      })
      .catch(function () {
        misses += 1;
        if (misses === 2) showStopped();
      });
  }

  function loop() {
    check().then(function () {
      setTimeout(loop, stopped ? 4000 : 1000);
    });
  }

  function used() {
    if (stopped || Date.now() - lastUse < Number(data.pause)) return;
    lastUse = Date.now();
    fetch("/__prg_used", { method: "POST", headers: { "X-PRG-Open": "1" } }).catch(function () {});
  }

  ["pointerdown", "keydown", "wheel", "touchmove", "scroll"].forEach(function (name) {
    document.addEventListener(name, used, { capture: true, passive: true });
  });

  document.addEventListener(
    "click",
    function (ev) {
      const link = ev.target.closest && ev.target.closest("a");
      if (!link || ev.button !== 0 || ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey) return;
      const href = link.getAttribute("href") || link.getAttribute("xlink:href") || "";
      const proof = link.dataset.proof;
      const place = proof || link.dataset.at;
      if (
        (place && !stopped) ||
        /^(cursor|vscode|vscode-insiders|windsurf):\/\/file\//.test(href)
      ) {
        ev.preventDefault();
        // The list looks at your copy of the code now, and opens the line in your editor. When
        // that is not possible, the browser shows the line on GitHub.
        const away = function (reason) {
          if (!href) {
            say(reason || "This code is not on GitHub, and not in your copy as it is shown here.");
            return;
          }
          const tab = open(href, "_blank");
          if (tab) tab.opener = null;
          else {
            say(reason || "This code is on GitHub.", "", "Open it", function () {
              open(href, "_blank", "noopener");
              bar.hidden = true;
            });
          }
        };
        fetch("/__prg_open?guide=" + data.guide, {
          method: "POST",
          headers: { "X-PRG-Open": "1" },
          body: place
            ? [proof ? "proof" : link.dataset.side || "", place, link.dataset.editor || ""].join(
                "\t",
              )
            : href,
        })
          .then(function (res) {
            return res.json();
          })
          .then(
            function (result) {
              if (result.answer === "github") away(result.reason);
              else if (result.answer === "follow") location.href = result.reason || href;
              else if (result.answer === "refused") say(result.reason);
            },
            function () {
              away();
              showStopped();
            },
          );
      } else if (stopped && href[0] !== "#") {
        const target = new URL(href, location.href);
        if (target.origin === location.origin && target.pathname !== location.pathname) {
          ev.preventDefault(); // The browser would replace this page with an error.
          showStopped();
          bar.querySelector("button").focus();
        }
      }
    },
    true,
  );

  // A place that has no address on GitHub still opens in the editor, also with the keyboard.
  document.querySelectorAll("a:is([data-at], [data-proof]):not([href])").forEach(function (link) {
    link.tabIndex = 0;
    link.setAttribute("role", "link");
    link.addEventListener("keydown", function (event) {
      if (event.key === "Enter") link.click();
    });
  });

  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) check();
  });
  if (data.message) say(data.message);
  setTimeout(loop, 1000);
})();
