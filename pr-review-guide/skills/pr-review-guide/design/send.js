// A copy to send: says what is in it and who could read the code with it, then gives the file.
(() => {
  const { make, button, saved, isCopy } = window.prg;
  const open = document.getElementById("send");
  open.hidden = isCopy || !saved.onDisk;
  if (open.hidden) return;

  const address = `/__prg_copy?guide=${location.pathname.split("/").pop()}`;
  const warning = make("p", { role: "status" });
  const get = make("a", { className: "btn primary", href: `${address}&file=yes`, download: "" });
  const box = make(
    "dialog",
    { id: "sendbox", ariaLabel: "A copy to send" },
    make("h2", { textContent: "A copy to send" }),
    make("p", {
      textContent:
        "One file that opens on any computer, without internet. It holds the guide with its code and diagrams.",
    }),
    make("p", {
      textContent:
        "It leaves out your questions, notes and marks, and the paths on your computer. Links go to GitHub.",
    }),
    warning,
    make(
      "div",
      { className: "row" },
      get,
      button("Close", () => box.close()),
    ),
  );
  document.body.append(box);
  get.addEventListener("click", () => setTimeout(() => box.close(), 300));

  open.onclick = async () => {
    warning.className = "note";
    warning.textContent = "Looking whether everybody can see this pull request…";
    get.hidden = true;
    box.showModal();
    try {
      const answer = await fetch(address, { method: "POST", headers: { "X-PRG-Open": "1" } });
      const { reason, warning: said } = await answer.json();
      warning.className = reason || said ? "guard" : "note";
      warning.textContent = reason || said || "Everybody can see this pull request.";
      get.textContent = said ? "Download it anyway" : "Download the copy";
      get.hidden = Boolean(reason);
    } catch {
      warning.className = "guard";
      warning.textContent = "The review list has stopped, so it cannot make a copy.";
    }
  };
})();
