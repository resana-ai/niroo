"use client";

import { PageTitle } from "@resana/ui/page-art";
import { buttonClass } from "@resana/ui/button";
import { Loader2, MessageCircle } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useState, useSyncExternalStore } from "react";
import { launchData, miniLogin } from "@/lib/mini";

function subscribe(onChange: () => void) {
  window.addEventListener("hashchange", onChange);
  window.addEventListener("popstate", onChange);
  return () => {
    window.removeEventListener("hashchange", onChange);
    window.removeEventListener("popstate", onChange);
  };
}

export function MiniLaunch() {
  const t = useTranslations("mini");
  const locale = useLocale();
  const signIn = useSyncExternalStore(
    subscribe,
    () => miniLogin(window.location.search, locale),
    () => miniLogin("", locale),
  );
  const initData = useSyncExternalStore(
    subscribe,
    () => launchData(window.location.hash),
    () => undefined,
  );
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!initData) return;
    const to = new URLSearchParams(window.location.search).get("to");
    fetch("/auth/mini", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ init_data: initData, to }),
    })
      .then(async (response) => {
        const body = (await response.json().catch(() => ({}))) as { redirect?: string };
        if (!response.ok || !body.redirect) throw new Error("launch refused");
        window.location.replace(body.redirect);
      })
      .catch(() => setFailed(true));
  }, [initData]);

  const opening = initData !== null && !failed;
  return (
    <section
      aria-live="polite"
      className="mx-auto mt-16 flex max-w-md flex-col items-center gap-4 rounded-card border border-line bg-surface p-8 text-center"
    >
      {opening ? (
        <>
          <Loader2 className="size-8 animate-spin text-violet-700 dark:text-sky" aria-hidden />
          <PageTitle className="text-xl font-bold" device="agent" center>
            {t("opening")}
          </PageTitle>
        </>
      ) : (
        <>
          <MessageCircle className="size-8 text-violet-700 dark:text-sky" aria-hidden />
          <PageTitle className="text-xl font-bold" device="agent" center>
            {failed ? t("failedTitle") : t("outsideTitle")}
          </PageTitle>
          <p className="text-sm leading-7 text-muted">
            {failed ? t("failedBody") : t("outsideBody")}
          </p>
          <a href={signIn} referrerPolicy="no-referrer" className={buttonClass("primary", "md")}>
            {t("signIn")}
          </a>
        </>
      )}
    </section>
  );
}
