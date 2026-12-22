(() => {
  const key = "library.theme";
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  const normalize = (value) => value === "light" || value === "dark" ? value : "auto";

  function readPreference() {
    try {
      return normalize(window.localStorage.getItem(key));
    } catch {
      return "auto";
    }
  }

  let preference = readPreference();

  function applyTheme() {
    document.documentElement.dataset.theme =
      preference === "auto" ? (system.matches ? "dark" : "light") : preference;
  }

  function update(value) {
    preference = normalize(value);
    applyTheme();
    window.dispatchEvent(new Event("library-theme-change"));
  }

  window.libraryTheme = {
    get preference() {
      return preference;
    },
    setPreference(value) {
      update(value);
      try {
        if (preference === "auto") window.localStorage.removeItem(key);
        else window.localStorage.setItem(key, preference);
      } catch {
        // The current tab retains the choice if storage is blocked.
      }
    },
  };

  applyTheme();
  system.addEventListener("change", () => {
    if (preference === "auto") applyTheme();
  });
  window.addEventListener("storage", (event) => {
    if (event.key === key || event.key === null) update(readPreference());
  });
})();
