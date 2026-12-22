"use client";

import { Check, Copy } from "lucide-react";
import { useState } from "react";
import { useChrome } from "@/components/chrome";

export function CopyButton({ value }: { value: string }) {
  const chrome = useChrome();
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        setDone(true);
        setTimeout(() => setDone(false), 1600);
      }}
      className="inline-flex h-9 shrink-0 items-center gap-1.5 rounded-control bg-surface px-3 text-sm font-semibold shadow-soft"
      aria-live="polite"
    >
      {done ? (
        <Check className="size-4 text-success-700 dark:text-success" aria-hidden />
      ) : (
        <Copy className="size-4" aria-hidden />
      )}
      {done ? chrome.copied : chrome.copy}
    </button>
  );
}
