import { useLayoutEffect, useState } from "react";

type ThemeMode = "light" | "dark";

const STORAGE_KEY = "medicine-dispenser-theme";

function getInitialTheme(): ThemeMode {
  const stored = window.localStorage.getItem(STORAGE_KEY);

  if (stored === "light" || stored === "dark") {
    return stored;
  }

  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<ThemeMode>(getInitialTheme);

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    window.localStorage.setItem(STORAGE_KEY, theme);
  }, [theme]);

  return (
    <div className="theme-toggle" role="group" aria-label="Appearance">
      <button
        type="button"
        className={`theme-toggle__option ${theme === "light" ? "is-active" : ""}`}
        aria-pressed={theme === "light"}
        onClick={() => setTheme("light")}
      >
        <span aria-hidden="true">☀</span>
        <span>Light</span>
      </button>

      <button
        type="button"
        className={`theme-toggle__option ${theme === "dark" ? "is-active" : ""}`}
        aria-pressed={theme === "dark"}
        onClick={() => setTheme("dark")}
      >
        <span aria-hidden="true">☾</span>
        <span>Dark</span>
      </button>
    </div>
  );
}
