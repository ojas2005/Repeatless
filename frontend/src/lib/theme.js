import { useEffect, useState } from "react";

const key = "repeatless-theme";
function storedTheme() {
  try {
    const value = localStorage.getItem(key);
    if (["light", "dark", "system"].includes(value)) return value;
  } catch {
    /* Storage can be unavailable in private browsers. */
  }
  return "system";
}
function applyTheme(preference) {
  const resolved =
    preference === "system"
      ? matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light"
      : preference;
  document.documentElement.dataset.theme = resolved;
  document.documentElement.classList.toggle("dark", resolved === "dark");
  document.documentElement.style.colorScheme = resolved;
  document
    .querySelector('meta[name="theme-color"]')
    ?.setAttribute("content", resolved === "dark" ? "#15181f" : "#ffffff");
  return resolved;
}
export function initializeTheme() {
  applyTheme(storedTheme());
}
export function useTheme() {
  const [theme, setTheme] = useState(storedTheme);
  const [resolvedTheme, setResolved] = useState(
    () => document.documentElement.dataset.theme || "light",
  );
  useEffect(() => {
    const update = () => setResolved(applyTheme(theme));
    update();
    try {
      localStorage.setItem(key, theme);
    } catch {
      /* Keep the in-memory preference. */
    }
    const media = matchMedia("(prefers-color-scheme: dark)");
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, [theme]);
  useEffect(() => {
    const sync = (event) => {
      if (event.key === key) setTheme(storedTheme());
    };
    window.addEventListener("storage", sync);
    return () => window.removeEventListener("storage", sync);
  }, []);
  return { theme, setTheme, resolvedTheme };
}
