// Runs before the page is drawn, so the chosen theme does not flash.
try {
  const chosen = localStorage.getItem("prg-theme");
  if (chosen) document.documentElement.dataset.theme = chosen;
} catch {
  // Storage can be off. The default theme stays.
}
