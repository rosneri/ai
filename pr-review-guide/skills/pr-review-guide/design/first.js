// The first screen: where to go from here.
(() => {
  const prg = window.prg;
  const { make } = prg;
  const screen = document.getElementById("start");

  prg.startFirst = () => {
    const stopped = prg.stopped();
    const row = make("div", { className: "go" });
    const link = (words, node, kind) => {
      const one = make("a", { className: `btn ${kind}`, href: `#${node.id}`, textContent: words });
      row.append(one);
    };
    if (stopped) link(`Continue where you stopped: ${stopped.words}`, stopped.node, "primary");
    if (prg.views.length > 1) {
      const walk = document.querySelector(".walk .step") || prg.sections()[0];
      const name = walk.closest(".walk")?.id;
      const words = name ? `Start with the ${name === "technical" ? "technical walk" : name}` : "";
      link(stopped ? "Start again" : words || "Start reading", walk, stopped ? "" : "primary");
      screen.querySelector(".points").after(row, prg.waysToRead());
    } else if (stopped) screen.querySelector(".points").after(row);
  };
})();
