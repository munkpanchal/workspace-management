// Runs before first paint (external file: the CSP allows no inline scripts). Light is the default.
(function () {
  try {
    var stored = localStorage.getItem("theme");
    var dark = stored === "dark";
    document.documentElement.classList.toggle("dark", dark);
  } catch {
    document.documentElement.classList.remove("dark");
  }
})();
