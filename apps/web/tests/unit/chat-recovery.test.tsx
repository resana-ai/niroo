import { STOP_TEXT } from "@resana/ui/agent-stop";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ComponentProps } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChatThread } from "@/components/chat-thread";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import type { Result } from "@/lib/actions/result";

const messages = { en, fa };
const unavailable = async () => {
  throw new Error("provider-internal-trace");
};
const ticket = {
  ticket: "temporary",
  ws_url: "wss://local.invalid",
  poll_url: "https://local.invalid/messages",
};
function mount(props: Partial<ComponentProps<typeof ChatThread>> = {}, locale: "en" | "fa" = "en") {
  return render(
    <NextIntlClientProvider messages={messages[locale]} locale={locale} timeZone="Asia/Tehran">
      <ChatThread connect={unavailable} send={unavailable} {...props} />
    </NextIntlClientProvider>,
  );
}
function type(value: string) {
  const input = screen.getByRole("textbox") as HTMLTextAreaElement;
  fireEvent.change(input, { target: { value } });
  return input;
}
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});
describe("Niroo draft recovery", () => {
  it.each(["fa", "en"] as const)(
    "allows an editable assistant starter without submitting in %s",
    async (locale) => {
      const send = vi.fn(async () => ({ ok: true as const, data: undefined }));
      const goal = messages[locale].ownerChat.interview;
      mount({ send, suggestions: [goal] }, locale);
      fireEvent.click(screen.getByRole("button", { name: goal }));
      const input = screen.getByRole("textbox") as HTMLTextAreaElement;
      expect(input.value).toBe(goal);
      expect(document.activeElement).toBe(input);
      expect(send).not.toHaveBeenCalled();
      expect(screen.queryByRole("button", { name: goal })).toBeNull();
      type("Ask about this role");
      fireEvent.click(screen.getByRole("button", { name: messages[locale].chat.send }));
      await waitFor(() => expect(send).toHaveBeenCalledWith("Ask about this role", undefined));
    },
  );
  it.each(["fa", "en"] as const)(
    "matches starter instructions to visible actions in %s",
    async (locale) => {
      const send = vi.fn(unavailable);
      const { draftHint, editingHint, interview } = messages[locale].ownerChat;
      mount(
        {
          send,
          empty: <span>Assistant</span>,
          starterHints: { choose: draftHint, editing: editingHint },
          suggestions: [interview],
          className: "min-h-0 flex-1",
        },
        locale,
      );
      await screen.findByText(messages[locale].chat.status.offline);
      expect(screen.getByText(draftHint)).toBeDefined();
      expect(document.querySelector("section")?.classList.contains("min-h-[26rem]")).toBe(false);
      fireEvent.click(screen.getByRole("button", { name: interview }));
      expect(screen.queryByText(draftHint)).toBeNull();
      expect(screen.getByText(editingHint)).toBeDefined();
      expect(screen.queryByRole("button", { name: interview })).toBeNull();
      type("");
      expect(screen.getByText(draftHint)).toBeDefined();
      expect(screen.queryByText(editingHint)).toBeNull();
      expect(send).not.toHaveBeenCalled();
    },
  );
  it.each(["fa", "en"] as const)(
    "restores a draft after a rate limit in %s with no vendor details",
    async (locale) => {
      const send = vi.fn(async () => ({
        ok: false as const,
        problem: { status: 429, detail: "provider-internal-trace" },
      }));
      mount({ send }, locale);
      const input = type("When can we meet?");
      fireEvent.click(screen.getByRole("button", { name: messages[locale].chat.send }));
      const alert = await screen.findByRole("alert");
      expect(alert.textContent).toBe(STOP_TEXT[locale].rate_limited);
      expect(input.value).toBe("When can we meet?");
      expect(document.querySelectorAll('[data-from="user"]')).toHaveLength(0);
      expect(document.body.textContent).not.toContain("provider-internal-trace");
      expect(send).toHaveBeenCalledTimes(1);
    },
  );
  it("keeps a newer draft during a failed send and recovers the old one only by request", async () => {
    let fail!: (error: Error) => void;
    const deferred = new Promise<Result>((_, reject) => {
      fail = reject;
    });
    const send = vi.fn(() => deferred);
    mount({ send });
    const input = type("First");
    fireEvent.keyDown(input, { key: "Enter", isComposing: true });
    expect(send).not.toHaveBeenCalled();
    fireEvent.keyDown(input, { key: "Enter" });
    type("Second");
    fireEvent.keyDown(input, { key: "Enter" });
    expect(send).toHaveBeenCalledTimes(1);
    await act(async () => fail(new Error("connection lost")));
    expect((await screen.findByRole("alert")).textContent).toBe(STOP_TEXT.en.unavailable);
    expect(input.value).toBe("Second");
    fireEvent.click(screen.getByText(en.chat.unsent));
    fireEvent.click(screen.getByText(en.chat.append));
    expect(input.value).toBe("Second\nFirst");
    expect(send).toHaveBeenCalledTimes(1);
  });
  it("routes an owner suggestion through recovery even if the service is offline", async () => {
    const send = vi.fn(async () => ({
      ok: false as const,
      problem: { status: 422, code: "NIROO_MISSING_PROOF" },
    }));
    mount({ send, request: { goal: "Review these shifts" } });
    expect((await screen.findByRole("alert")).textContent).toBe(STOP_TEXT.en.missing_proof);
    expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe("Review these shifts");
    expect(send).toHaveBeenCalledTimes(1);
  });
  it("never posts a suggestion from a dialog that closed during mount", async () => {
    const send = vi.fn(unavailable);
    const root = mount({ send, request: { goal: "Never send" } });
    root.unmount();
    await act(async () => Promise.resolve());
    expect(send).not.toHaveBeenCalled();
  });
  it("keeps typed text through a file rejection and never exposes internal diagnostics", async () => {
    const upload = vi.fn(async () => ({
      ok: false as const,
      problem: { status: 413, detail: "provider-internal-trace" },
    }));
    mount({ upload });
    const input = type("My skills");
    fireEvent.change(screen.getByLabelText(en.chat.attach), {
      target: { files: [new File(["fixture"], "example.pdf")] },
    });
    expect((await screen.findByRole("alert")).textContent).toBe(en.chat.uploadRejected);
    expect(input.value).toBe("My skills");
    expect(upload).toHaveBeenCalledTimes(1);
  });
  it("backs off on repeated expired tickets and cancels retries after closing", async () => {
    vi.useFakeTimers();
    const connect = vi.fn(async () => ({ ok: true as const, data: ticket }));
    const poll = vi.fn(async () => new Response(null, { status: 401 }));
    vi.stubGlobal(
      "WebSocket",
      class {
        constructor() {
          throw new Error("poll only");
        }
      },
    );
    vi.stubGlobal("fetch", poll);
    const root = mount({ connect });
    await act(async () => vi.advanceTimersByTimeAsync(1000));
    expect(screen.getByText(en.chat.status.offline)).toBeTruthy();
    expect(poll).toHaveBeenCalledTimes(1);
    await act(async () => vi.advanceTimersByTimeAsync(1200));
    expect(poll).toHaveBeenCalledTimes(2);
    root.unmount();
    await act(async () => vi.advanceTimersByTimeAsync(10_000));
    expect(connect).toHaveBeenCalledTimes(2);
  });
  it("keeps the last message and restores a failed action without replaying or converting it to text", async () => {
    const connect = vi.fn(async () => ({ ok: true as const, data: ticket }));
    const send = vi.fn(async () => ({
      ok: false as const,
      problem: { status: 409, code: "NIROO_APPROVAL_REQUIRED" },
    }));
    const item = {
      id: "1",
      from: "niroo",
      text: "Please review",
      buttons: [[{ text: "Confirm", data: "pick:1" }]],
      at: "2026-12-24T12:00:00.000Z",
    };
    const poll = vi
      .fn()
      .mockResolvedValueOnce(Response.json({ items: [item], cursor: "1" }))
      .mockResolvedValueOnce(new Response(null, { status: 503 }));
    vi.stubGlobal(
      "WebSocket",
      class {
        constructor() {
          throw new Error("poll only");
        }
      },
    );
    vi.stubGlobal("fetch", poll);
    mount({ connect, send });
    const input = type("Keep this");
    fireEvent.click(await screen.findByRole("button", { name: "Confirm" }));
    expect((await screen.findByRole("alert")).textContent).toBe(STOP_TEXT.en.approval_required);
    await waitFor(() =>
      expect((screen.getByRole("button", { name: "Confirm" }) as HTMLButtonElement).disabled).toBe(
        false,
      ),
    );
    expect(screen.getByText("Please review")).toBeTruthy();
    expect(input.value).toBe("Keep this");
    expect(send).toHaveBeenCalledTimes(1);
  });
});
