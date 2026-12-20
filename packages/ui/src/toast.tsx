"use client";

import { createContext, type ReactNode, useCallback, useContext, useMemo, useState } from "react";
import { cx } from "./cx";

type ToastTone = "info" | "success" | "danger";
interface ToastItem {
  id: number;
  text: string;
  tone: ToastTone;
  action?: { label: string; onClick: () => void };
}
interface ToastApi {
  show: (text: string, options?: { tone?: ToastTone; action?: ToastItem["action"] }) => void;
}

const ToastContext = createContext<ToastApi>({ show: () => undefined });

export function useToast(): ToastApi {
  return useContext(ToastContext);
}

const tones: Record<ToastTone, string> = {
  info: "border-sky/40",
  success: "border-success/50",
  danger: "border-red-copper/60",
};

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const show = useCallback<ToastApi["show"]>((text, options) => {
    const id = Date.now() + Math.random();
    setItems((current) => [
      ...current.slice(-2),
      { id, text, tone: options?.tone ?? "info", action: options?.action },
    ]);
    setTimeout(() => setItems((current) => current.filter((item) => item.id !== id)), 5200);
  }, []);
  const api = useMemo(() => ({ show }), [show]);
  return (
    <ToastContext.Provider value={api}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex flex-col items-center gap-2 px-4 sm:bottom-6"
      >
        {items.map((item) => (
          <div
            key={item.id}
            role="status"
            className={cx(
              "pointer-events-auto flex w-full max-w-md items-center justify-between gap-3 rounded-control border-s-4 bg-ink-950 px-4 py-3 text-sm text-ink-100 shadow-xl animate-[rise_240ms_var(--ease-flow)] dark:bg-ink-100 dark:text-ink-950",
              tones[item.tone],
            )}
          >
            <span>{item.text}</span>
            {item.action ? (
              <button
                type="button"
                className="shrink-0 font-bold text-sky underline-offset-4 hover:underline dark:text-sky-700"
                onClick={item.action.onClick}
              >
                {item.action.label}
              </button>
            ) : null}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}
