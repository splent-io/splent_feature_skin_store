/* Light or dark, for splent.io, docs.splent.io and marketplace.splent.io.
   This file is the same, byte for byte, in the three. Load it in <head>
   without defer, so the page never paints in the other theme first.

   The choice travels between the three sites in a cookie of splent.io. With
   none stored, the page follows the system. */
(function () {
  var KEY = "splent-theme";
  var root = document.documentElement;
  var system = window.matchMedia("(prefers-color-scheme: dark)");

  function stored() {
    var match = document.cookie.match(/(?:^|; )splent-theme=(light|dark)(?:;|$)/);
    if (match) return match[1];
    try {
      var value = localStorage.getItem(KEY);
      return value === "light" || value === "dark" ? value : null;
    } catch (e) {
      return null;
    }
  }

  function apply() {
    root.setAttribute("data-theme", stored() || (system.matches ? "dark" : "light"));
  }

  function store(theme) {
    var shared = /(^|\.)splent\.io$/.test(location.hostname);
    document.cookie =
      KEY + "=" + theme + "; path=/; max-age=31536000; samesite=lax" +
      (shared ? "; domain=splent.io; secure" : "");
    try {
      localStorage.setItem(KEY, theme);
    } catch (e) {}
  }

  apply();
  if (system.addEventListener) system.addEventListener("change", apply);
  // A page the browser kept in memory may be older than the last choice.
  window.addEventListener("pageshow", apply);

  document.addEventListener("click", function (event) {
    if (!event.target.closest("[data-theme-toggle]")) return;
    store(root.getAttribute("data-theme") === "dark" ? "light" : "dark");
    apply();
  });
})();
