"use client";

import { deviceScene } from "@resana/ui/iso/devices";
import { IsoPicture } from "@resana/ui/iso/picture";
import { MessageCircleMore, Sparkles, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useCallback, useEffect, useRef, useState } from "react";
import { ChatThread } from "@/components/chat-thread";
import { usePathname } from "@/i18n/navigation";
import { ownerSay, ownerTicket } from "@/lib/actions/owner";

const roleScene = deviceScene(["agent", "people", "calendar"]);
const teamScene = deviceScene(["workflow", "agent", "approval"]);

const OPEN = "niroo:owner-chat";
const ASK = "resana:copilot-ask";

/** Opens the chat with Niroo; the button sits in the sidebar, or as an icon in the phone header. */
export function OwnerChatButton({ variant }: { variant: "side" | "icon" | "header" }) {
  const t = useTranslations("ownerChat");
  const open = () => window.dispatchEvent(new Event(OPEN));
  if (variant !== "side") {
    return (
      <button
        type="button"
        onClick={open}
        aria-haspopup="dialog"
        aria-label={t("open")}
        title={t("open")}
        data-slot="header-assistant"
        className={`shrink-0 items-center justify-center gap-2 rounded-control text-sm font-medium text-fg hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring ${variant === "icon" ? "inline-flex size-11" : "hidden h-10 border border-line px-3 lg:inline-flex"}`}
      >
        <Sparkles className="size-[1.125rem]" aria-hidden />
        {variant === "header" ? t("open") : null}
      </button>
    );
  }
  return (
    <button
      type="button"
      onClick={open}
      aria-haspopup="dialog"
      className="flex h-10 w-full items-center gap-3 rounded-control px-3 text-start text-sm font-medium text-accent hover:bg-chrome-hover"
    >
      <MessageCircleMore className="size-[18px]" aria-hidden />
      <span className="flex-1 truncate">{t("open")}</span>
    </button>
  );
}

export function OwnerChat() {
  const t = useTranslations("ownerChat");
  const pathname = usePathname();
  const modal = useRef<HTMLDialogElement>(null);
  const [open, setOpen] = useState(false);
  const [request, setRequest] = useState<{ goal: string }>();
  function close() {
    setRequest(undefined);
    setOpen(false);
  }
  const hire = pathname.match(/^\/hires\/([^/]+)/)?.[1];
  const hireId = hire && hire !== "new" ? hire : undefined;
  const send = useCallback(
    (text: string, action?: string) => ownerSay(text, action, hireId),
    [hireId],
  );

  useEffect(() => {
    const show = () => setOpen(true);
    window.addEventListener(OPEN, show);
    return () => window.removeEventListener(OPEN, show);
  }, []);

  useEffect(() => {
    const ask = (event: Event) => {
      const goal = (event as CustomEvent<{ goal?: string }>).detail?.goal;
      setOpen(true);
      if (typeof goal === "string" && goal.trim()) setRequest({ goal: goal.trim() });
    };
    window.addEventListener(ASK, ask);
    return () => window.removeEventListener(ASK, ask);
  }, []);

  useEffect(() => {
    if (!open) return;
    const dialog = modal.current;
    if (!dialog) return;
    const previous = document.activeElement;
    dialog.showModal();
    return () => {
      dialog.close();
      if (previous instanceof HTMLElement && previous.isConnected)
        previous.focus({ preventScroll: true });
    };
  }, [open]);

  return (
    <dialog
      ref={modal}
      aria-label={t("title")}
      onCancel={() => close()}
      onKeyDown={(event) => {
        if (event.key !== "Tab") return;
        const tabStops = Array.from(
          event.currentTarget.querySelectorAll<HTMLElement>(
            "button:not(:disabled),textarea:not(:disabled),input:not(:disabled),a[href],summary",
          ),
        ).filter((control) => control.tabIndex >= 0 && control.getClientRects().length);
        const first = tabStops.at(0);
        const last = tabStops.at(-1);
        if (first && last && document.activeElement === (event.shiftKey ? first : last)) {
          event.preventDefault();
          (event.shiftKey ? last : first).focus();
        }
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) close();
      }}
      className="fixed inset-0 m-0 h-dvh max-h-dvh w-full max-w-full justify-end border-none bg-transparent p-0 text-fg open:flex backdrop:bg-ink-950/40 backdrop:backdrop-blur-sm"
    >
      {open ? (
        <div className="flex h-full w-full max-w-md animate-pop flex-col gap-3 bg-bg p-3 shadow-2xl sm:p-4">
          <div className="flex items-center justify-between px-1">
            <div>
              <p className="font-bold">{t("title")}</p>
              <p className="text-xs text-muted">{hireId ? t("aboutHire") : t("body")}</p>
            </div>
            <button
              type="button"
              onClick={() => close()}
              aria-label={t("close")}
              className="grid size-11 shrink-0 place-items-center rounded-control text-muted hover:bg-fg/5"
            >
              <X className="size-5" aria-hidden />
            </button>
          </div>
          <ChatThread
            connect={ownerTicket}
            starterHints={{ choose: t("draftHint"), editing: t("editingHint") }}
            empty={
              <div className="mx-auto grid max-w-[18rem] gap-3 text-center">
                <IsoPicture scene={hireId ? roleScene : teamScene} className="mx-auto w-full" />
              </div>
            }
            send={send}
            suggestions={hireId ? [t("progress"), t("interview")] : [t("roles"), t("approve")]}
            request={request}
            placeholder={t("placeholder")}
            className="min-h-0 flex-1"
          />
        </div>
      ) : null}
    </dialog>
  );
}
