/* Light or dark theme. Light is the default; the choice is remembered. */
(function () {
  var KEY = "cg-theme";

  function saved() {
    try { return localStorage.getItem(KEY) === "dark" ? "dark" : "light"; }
    catch (error) { return "light"; }
  }

  function apply(theme) {
    document.documentElement.setAttribute("data-theme", theme);
  }

  apply(saved());

  window.cgTheme = {
    get: function () { return document.documentElement.getAttribute("data-theme"); },
    set: function (theme) {
      apply(theme);
      try { localStorage.setItem(KEY, theme); } catch (error) { /* private mode */ }
      document.dispatchEvent(new CustomEvent("cg-theme"));
    }
  };

  // Keep other open tabs in step.
  window.addEventListener("storage", function (event) {
    if (event.key === KEY) {
      apply(saved());
      document.dispatchEvent(new CustomEvent("cg-theme"));
    }
  });
})();
