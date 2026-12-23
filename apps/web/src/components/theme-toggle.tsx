"use client";

import { Monitor, Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";
import { useChrome } from "@/components/chrome";
import { THEME_COOKIE, type Theme } from "@/lib/theme";

const ORDER: Theme[] = ["dark", "light", "system"];
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

function read(): Theme {
  const match = document.cookie.match(new RegExp(`(?:^|; )${THEME_COOKIE}=(light|dark|system)`));
  return (match?.[1] as Theme | undefined) ?? "dark";
}

function apply(theme: Theme) {
  const dark =
    theme === "dark" || (theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
}

export function ThemeToggle() {
  const chrome = useChrome();
  const theme = useSyncExternalStore(subscribe, read, () => "dark" as Theme);
  const next = ORDER[(ORDER.indexOf(theme) + 1) % ORDER.length] ?? "system";
  const Icon = theme === "dark" ? Moon : theme === "light" ? Sun : Monitor;
  return (
    <button
      type="button"
      onClick={() => {
        document.cookie = `${THEME_COOKIE}=${next}; path=/; max-age=31536000; samesite=lax`;
        apply(next);
        for (const listener of listeners) listener();
      }}
      className="inline-flex size-10 items-center justify-center rounded-control text-muted transition-colors hover:bg-fg/5 hover:text-fg"
      aria-label={chrome.theme[theme]}
      title={chrome.theme[theme]}
    >
      <Icon className="size-5" aria-hidden />
    </button>
  );
}
