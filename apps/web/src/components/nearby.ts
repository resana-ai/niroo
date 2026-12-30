"use client";

import { type RefObject, useEffect, useState } from "react";

/** Mount an expensive illustration once, before a visitor reaches its reserved space. */
export function useNearby(ref: RefObject<Element | null>): boolean {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const target = ref.current;
    if (!target || ready) return;
    const reveal = () => setReady(true);
    if (typeof IntersectionObserver === "undefined") {
      const fallback = window.setTimeout(reveal, 0);
      return () => window.clearTimeout(fallback);
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((entry) => entry.isIntersecting)) reveal();
      },
      { rootMargin: "360px 0px" },
    );
    observer.observe(target);
    window.addEventListener("beforeprint", reveal);
    target.addEventListener("focusin", reveal);
    return () => {
      observer.disconnect();
      window.removeEventListener("beforeprint", reveal);
      target.removeEventListener("focusin", reveal);
    };
  }, [ready, ref]);
  return ready;
}
