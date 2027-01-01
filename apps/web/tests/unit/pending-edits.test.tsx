import { act, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AdEditor } from "@/components/ad-editor";
import { TemplatesForm } from "@/components/settings/templates-form";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";

const { regenerateAd, saveTemplates, show } = vi.hoisted(() => ({
  regenerateAd: vi.fn(),
  saveTemplates: vi.fn(),
  show: vi.fn(),
}));
vi.mock("@resana/ui/toast", () => ({ useToast: () => ({ show }) }));
vi.mock("@/components/copy-button", () => ({ CopyButton: () => null }));
vi.mock("@/components/refine", () => ({ Refine: () => null }));
vi.mock("@/lib/actions/owner", () => ({ regenerateAd, decideApproval: vi.fn() }));
vi.mock("@/lib/actions/settings", () => ({ saveTemplates }));

function deferred() {
  let finish!: () => void;
  const wait = new Promise<void>((resolve) => {
    finish = resolve;
  });
  return { wait, finish };
}

beforeEach(() => {
  vi.resetAllMocks();
});

describe.each(["en", "fa"] as const)("unsaved edits in %s", (locale) => {
  const messages = locale === "fa" ? fa : en;
  const first = locale === "fa" ? "محل کار را بنویس" : "Include the work location";
  const next = locale === "fa" ? "ساعت کار را هم بنویس" : "Mention the hours too";

  it("retains edits made after submitting a template, then saves them separately", async () => {
    const pending = deferred();
    const labels = messages.settings.templates;
    const item = { kind: "invite" as const, body: first, approved_for_auto: false };
    const initial = { tone: "formal" as const, items: [item] };
    saveTemplates.mockImplementationOnce(async () => {
      await pending.wait;
      return { ok: true, data: initial };
    });
    render(
      <NextIntlClientProvider locale={locale} messages={messages} timeZone="UTC">
        <TemplatesForm initial={initial} />
      </NextIntlClientProvider>,
    );
    const field = screen.getByRole("textbox", { name: labels.kinds.invite });
    const save = screen.getByRole("button", { name: labels.save });
    fireEvent.click(save);
    expect(saveTemplates).toHaveBeenCalledWith(initial);
    fireEvent.change(field, { target: { value: next } });
    await act(async () => pending.finish());
    expect(field).toHaveValue(next);
    expect(show).toHaveBeenCalledWith(labels.editsPending);

    const edited = { ...initial, items: [{ ...item, body: next }] };
    saveTemplates.mockResolvedValueOnce({ ok: true, data: edited });
    await act(async () => {
      fireEvent.click(save);
    });
    expect(saveTemplates).toHaveBeenLastCalledWith(edited);
    expect(show).toHaveBeenLastCalledWith(labels.saved, { tone: "success" });
  });

  it.each(["quick", "later", "unchanged"])("keeps unsent ad notes (%s)", async (scenario) => {
    const pending = deferred();
    const labels = messages.ad;
    regenerateAd.mockImplementationOnce(async () => {
      await pending.wait;
      return { ok: true, data: { version: 2 } };
    });
    render(
      <NextIntlClientProvider locale={locale} messages={messages} timeZone="UTC">
        <AdEditor
          hireId="project"
          variants={{ resana: { title: "Manager", body: "Full time" } }}
          status="draft"
          version={1}
          pendingAction={null}
        />
      </NextIntlClientProvider>,
    );
    const field = screen.getByRole("textbox", { name: labels.rewriteTitle });
    const quick = scenario === "quick";
    fireEvent.change(field, { target: { value: first } });
    fireEvent.click(
      screen.getByRole("button", { name: quick ? labels.quick.shorter : labels.rewrite }),
    );
    expect(regenerateAd).toHaveBeenCalledWith("project", quick ? labels.quick.shorter : first);
    if (scenario === "later") fireEvent.change(field, { target: { value: next } });
    await act(async () => pending.finish());
    expect(field).toHaveValue(quick ? first : scenario === "later" ? next : "");
    expect(regenerateAd).toHaveBeenCalledOnce();
  });
});
