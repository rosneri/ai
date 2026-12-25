// Runs before the page is drawn, so the theme does not flash: the chosen one, or the computer's.
(() => {
  const root = document.documentElement;
  const light = matchMedia("(prefers-color-scheme: light)");
  const chosen = () => {
    try {
      return localStorage.getItem("prg-theme");
    } catch {
      return null; // Storage can be off.
    }
  };
  const apply = () => {
    root.dataset.theme = chosen() || (light.matches ? "light" : "dark");
  };
  apply();
  light.addEventListener("change", () => {
    apply();
    document.dispatchEvent(new CustomEvent("prg-theme"));
  });
})();
