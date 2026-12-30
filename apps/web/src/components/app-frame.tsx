import { headers } from "next/headers";
import { redirect as hardRedirect } from "next/navigation";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getNow } from "next-intl/server";
import type { ReactNode } from "react";
import { AppShell } from "@/components/app-shell";
import { Wordmark } from "@/components/brand";
import { ReadCooldown } from "@/components/read-cooldown";
import { ApiError } from "@/lib/api/errors";
import { redirect } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { getSession } from "@/lib/auth";
import { copilotEndpoint, reviewLinks } from "@/lib/copilot-launcher";
import { me } from "@/lib/membership";

export async function AppFrame({ children }: { children: ReactNode }) {
  const locale = await getLocale();
  const session = await getSession();
  if (!session) {
    const next = (await headers()).get("x-resana-return-to") || "/";
    return hardRedirect(`/auth/login?${new URLSearchParams({ next, locale })}`);
  }
  const profile = await me().catch((error: unknown) => {
    if (error instanceof ApiError && error.status === 429) return error;
    throw error;
  });
  if (profile instanceof ApiError) {
    return (
      <main
        className="grid min-h-svh content-center px-4 py-6"
        aria-labelledby="read-cooldown-title"
      >
        <div className="flex items-center justify-center">
          <Wordmark />
        </div>
        <ReadCooldown fa={locale === "fa"} retryAfter={profile.problem.retry_after?.toString()} />
      </main>
    );
  }
  if (profile.businesses.length === 0) return redirect({ href: "/start", locale });
  const current = profile.businesses.some((b) => b.business_id === session.business)
    ? session.business
    : profile.businesses[0]?.business_id;
  const base = copilotEndpoint(
    process.env.RESANA_HIRE_COPILOT_URL ?? process.env.RESANA_COPILOT_URL,
  );
  const business =
    base && current
      ? (await (await api({ business: current })).GET("/v1/business").catch(() => null))?.data
      : undefined;
  const org =
    business &&
    business.id === current &&
    "resana_org_id" in business &&
    typeof business.resana_org_id === "string"
      ? business.resana_org_id
      : null;
  const approvals = current
    ? ((await (await api({ business: current })).GET("/v1/approvals")).data ?? [])
    : [];
  const budgets = profile.businesses.find((b) => b.business_id === current)?.pending_budgets ?? 0;
  const pending = approvals.filter((a) => a.status === "pending" && a.can_decide).length + budgets;
  return (
    <NextIntlClientProvider now={await getNow()}>
      <AppShell
        user={{ name: profile.user.name ?? session.name, phone: session.phone }}
        businesses={profile.businesses.map((b) => ({
          business_id: b.business_id,
          name: b.name,
          role: b.role,
          powers: b.powers,
        }))}
        current={current}
        pending={pending}
        locale={locale}
        copilotUrl={reviewLinks(base, org, locale === "fa" ? "fa" : "en")[0]?.href ?? null}
      >
        {children}
      </AppShell>
    </NextIntlClientProvider>
  );
}
