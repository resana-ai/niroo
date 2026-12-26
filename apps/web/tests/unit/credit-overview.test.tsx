import { ToastProvider } from "@resana/ui/toast";
import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider, createTranslator } from "next-intl";
import type { ReactNode } from "react";
import { expect, it, vi } from "vitest";
import BillingSettings from "@/app/[locale]/(app)/settings/billing/page";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";

const { actor, get, checkout, ownerOnly } = vi.hoisted(() => ({
  actor: { locale: "en" as "en" | "fa" },
  get: vi.fn(),
  checkout: vi.fn(),
  ownerOnly: vi.fn(),
}));
vi.mock("next-intl/server", () => ({
  getLocale: async () => actor.locale,
  setRequestLocale: vi.fn(),
  getTranslations: async () =>
    createTranslator({
      locale: actor.locale,
      messages: (actor.locale === "fa" ? fa : en).settings.billing,
    }),
}));
vi.mock("@/lib/membership", () => ({ ownerOnly }));
vi.mock("@/lib/api/client", () => ({ api: async () => ({ GET: get }) }));
vi.mock("@/lib/api/errors", () => ({ unwrap: (input: unknown) => input }));
vi.mock("@/lib/actions/owner", () => ({ checkout }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

it.each(["en", "fa"] as const)(
  "keeps the trial, banked purchases and a payment needing review separate in %s",
  async (locale) => {
    actor.locale = locale;
    const messages = locale === "fa" ? fa : en;
    const copy = messages.settings.billing;
    get.mockResolvedValueOnce({
      plan: "plus",
      active_projects: 3,
      concurrent_limit: 3,
      prices: { plus: { amount: 34900000 }, project: { amount: 14900000 } },
      usage: {
        sms_today: 2,
        asr_seconds_today: 1,
        unused_trial: 1,
        unused_paid_credits: 1,
        payments_to_review: 1,
      },
      credits: [
        { id: "credit", kind: "free", status: "available", created_at: "2026-12-28T05:10:00Z" },
      ],
    });
    const body = await BillingSettings({
      params: Promise.resolve({ locale }),
      searchParams: Promise.resolve({ paid: "1" }),
    });
    render(
      <NextIntlClientProvider locale={locale} messages={messages} timeZone="UTC">
        <ToastProvider>{body}</ToastProvider>
      </NextIntlClientProvider>,
    );
    expect(ownerOnly).toHaveBeenCalledWith(locale);
    expect(screen.getByText(copy.trial)).toBeTruthy();
    expect(screen.getByText(copy.banked)).toBeTruthy();
    expect(screen.getByText(copy.creditStatus.saved)).toBeTruthy();
    expect(screen.getByText(copy.review)).toBeTruthy();
    expect(screen.getByText(copy.paid)).toBeTruthy();
    expect(screen.getByRole("link", { name: copy.refresh }).getAttribute("href")).toBe(
      "/settings/billing",
    );
    expect(checkout).not.toHaveBeenCalled();
  },
);
