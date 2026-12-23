"use client";

import { Clock3, RefreshCw } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";

/** Only re-read the current URL on request. Never retry an action or expose its payload. */
export function ReadCooldown({ fa, retryAfter }: { fa: boolean; retryAfter?: string | null }) {
  const router = useRouter();
  const delay = retryAfter && /^\d{1,5}$/.test(retryAfter) ? Number(retryAfter) : 60;
  const [remaining, setRemaining] = useState(delay);
  const [attempt, setAttempt] = useState(0);
  const [pending, startTransition] = useTransition();
  useEffect(() => {
    // A backgrounded phone can pause timers for longer than the entire quota
    // window. Reconcile elapsed time when the page becomes visible again.
    const deadline = Date.now() + delay * 1000;
    let timer: ReturnType<typeof setTimeout>;
    const update = () => {
      clearTimeout(timer);
      const left = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
      setRemaining(left);
      if (left) timer = setTimeout(update, 1000);
    };
    timer = setTimeout(update, 1000);
    document.addEventListener("visibilitychange", update);
    return () => {
      clearTimeout(timer);
      document.removeEventListener("visibilitychange", update);
    };
  }, [attempt, delay]);

  const seconds = remaining.toLocaleString(fa ? "fa-IR" : "en");
  return (
    <section
      aria-labelledby="read-cooldown-title"
      className="mx-auto my-10 flex max-w-md flex-col gap-4 rounded-card border border-line bg-surface p-5"
    >
      <Clock3 aria-hidden className="size-6" />
      <h2 className="text-lg font-semibold" id="read-cooldown-title">
        {fa ? "کمی صبر کنید" : "Please wait before reloading"}
      </h2>
      <p className="text-sm leading-6 text-muted">
        {fa
          ? "تعداد درخواست‌های شما در این دقیقه به حد مجاز رسیده است. صفحه و فیلترهایتان حفظ می‌شوند."
          : "You’ve reached this minute’s request limit. Your current page and filters will stay in place."}
      </p>
      {remaining > 0 ? (
        <p className="text-sm tabular-nums" aria-live="off">
          {fa
            ? `تا تلاش بعدی ${seconds} ثانیه مانده است.`
            : `Try again in ${seconds} ${remaining === 1 ? "second" : "seconds"}.`}
        </p>
      ) : null}
      <p role="status" className="text-sm empty:hidden">
        {remaining === 0 && !pending
          ? fa
            ? "اکنون می‌توانید دوباره تلاش کنید."
            : "You can try again now."
          : null}
      </p>
      <div>
        <button
          className="inline-flex min-h-11 items-center gap-2 rounded-control bg-fg px-4 font-semibold text-bg disabled:opacity-60"
          type="button"
          disabled={remaining > 0 || pending}
          onClick={() => {
            setRemaining(delay);
            setAttempt((n) => n + 1);
            startTransition(() => router.refresh());
          }}
        >
          <RefreshCw aria-hidden className="size-4" />
          {pending
            ? fa
              ? "در حال بارگیری…"
              : "Reloading…"
            : fa
              ? "بارگیری دوباره"
              : "Reload page"}
        </button>
      </div>
    </section>
  );
}
