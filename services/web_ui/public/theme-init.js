(() => {
  let preference = "system";
  try {
    preference = localStorage.getItem("idea-studio.theme") || "system";
  } catch {
    /* storage can be unavailable */
  }
  const theme =
    preference === "light" || preference === "dark"
      ? preference
      : window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
  document.documentElement.dataset.theme = theme;
  document.documentElement.style.colorScheme = theme;
  try {
    document.documentElement.dataset.density =
      localStorage.getItem("idea-studio.density") === "compact"
        ? "compact"
        : "comfortable";
  } catch {
    /* optional preference */
  }
})();
