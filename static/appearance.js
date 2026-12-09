"use strict";
// Motyw (dzień/noc) i widok (telefon/laptop). Ładowane w <head>, żeby strona nie mignęła złym motywem.
(() => {
  const KEY = "asystent-wyglad"; // osobno od danych użytkownika
  const root = document.documentElement;
  const dark = matchMedia("(prefers-color-scheme: dark)");
  const roomy = matchMedia("(min-width: 900px)");
  const narrow = matchMedia("(max-width: 699px)"); // tu widok laptopa się nie mieści
  let chosen = {};

  function load() {
    try {
      const saved = JSON.parse(localStorage.getItem(KEY));
      chosen = {};
      if (["light", "dark"].includes(saved?.theme)) chosen.theme = saved.theme;
      if (["phone", "wide"].includes(saved?.layout)) chosen.layout = saved.layout;
    } catch {
      // zablokowany lub uszkodzony zapis: zostaje to, co wybrano w tej karcie
    }
  }

  function apply() {
    root.dataset.theme = chosen.theme ?? (dark.matches ? "dark" : "light");
    root.dataset.layout = narrow.matches ? "phone" : chosen.layout ?? (roomy.matches ? "wide" : "phone");
    const theme = document.getElementById("theme-toggle");
    const layout = document.getElementById("layout-toggle");
    if (!theme || !layout) return;
    theme.setAttribute("aria-pressed", root.dataset.theme === "dark");
    layout.setAttribute("aria-pressed", root.dataset.layout === "wide");
    layout.hidden = narrow.matches;
  }

  function choose(key, value) {
    chosen[key] = value;
    try {
      localStorage.setItem(KEY, JSON.stringify(chosen));
    } catch {
      // wybór działa do zamknięcia strony
    }
    apply();
  }

  load();
  apply();
  for (const query of [dark, roomy, narrow]) query.addEventListener("change", apply);
  addEventListener("storage", (event) => {
    if (event.key !== KEY && event.key !== null) return;
    load();
    apply();
  });
  addEventListener("DOMContentLoaded", () => {
    document.getElementById("theme-toggle").onclick = () =>
      choose("theme", root.dataset.theme === "dark" ? "light" : "dark");
    document.getElementById("layout-toggle").onclick = () =>
      choose("layout", root.dataset.layout === "wide" ? "phone" : "wide");
    apply();
  });
})();
