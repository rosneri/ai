// The keys that work in a guide, in one place.
(() => {
  const { make, button, isCopy } = window.prg;
  const KEYS = [
    ["→ and ←", "The next and the previous step or section"],
    ["Alt+Q", "Ask about the selected text, or about the item with the focus"],
    ["Esc", "Close what is open: an item, a question, the focus mode"],
    ["Tab and Enter", "Go to a link or a button, and use it"],
    ["J and K", "The next and the previous item, in focus mode"],
    ["Ctrl+P or ⌘P", "Print the whole guide"],
    ["?", "Show this"],
  ];
  const rows = KEYS.filter(([key]) => key !== "Alt+Q" || !isCopy).flatMap(([key, text]) => [
    make("dt", {}, make("kbd", { textContent: key })),
    make("dd", { textContent: text }),
  ]);
  const box = make(
    "dialog",
    { id: "keysbox", ariaLabel: "Keys" },
    make("h2", { textContent: "Keys" }),
    make("dl", {}, ...rows),
    button("Close", () => box.close()),
  );
  document.body.append(box);
  const open = () => box.open || box.showModal();
  document.getElementById("keys").onclick = open;
  document.addEventListener("keydown", (event) => {
    if (event.key !== "?" || event.target.closest("textarea, input, [contenteditable]")) return;
    event.preventDefault();
    open();
  });
})();
