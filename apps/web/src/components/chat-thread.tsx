"use client";

import { failureReason, STOP_TEXT } from "@resana/ui/agent-stop";
import { Button } from "@resana/ui/button";
import { NirooMark } from "@resana/ui/product-icon";
import { CircleAlert, ExternalLink, Paperclip, SendHorizontal } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import {
  type FormEvent,
  type ReactNode,
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  useTransition,
} from "react";
import type { Result } from "@/lib/actions/result";
import type { Problem } from "@/lib/api/errors";
import { formatTime, type Locale } from "@/lib/format";

interface ChatButton {
  text: string;
  data?: string;
  url?: string;
}

interface Entry {
  id: string;
  from: string;
  text: string;
  buttons: ChatButton[][];
  at: string;
  pending?: boolean;
}

interface Ticket {
  ticket: string;
  ws_url: string;
  poll_url: string;
}

type Status = "connecting" | "live" | "polling" | "offline";

function notice(locale: Locale, problem?: Problem): string {
  const code = typeof problem?.code === "string" ? problem.code.replace(/^niroo_/i, "") : undefined;
  return STOP_TEXT[locale][
    failureReason(problem?.status ?? 0, { code, stop_reason: problem?.stop_reason })
  ];
}

function merge(current: Entry[], incoming: Entry[]): Entry[] {
  const known = new Set(current.filter((entry) => !entry.pending).map((entry) => entry.id));
  const fresh = incoming.filter((entry) => !known.has(entry.id));
  if (!fresh.length) return current;
  const echoed = new Set(fresh.filter((entry) => entry.from === "user").map((entry) => entry.text));
  const kept = current.filter((entry) => !(entry.pending && echoed.has(entry.text)));
  return [...kept, ...fresh];
}

export function ChatThread({
  connect,
  send,
  upload,
  startAction,
  request,
  suggestions,
  starterHints,
  empty,
  placeholder,
  className,
  onUpdate,
}: {
  connect: () => Promise<Result<Ticket>>;
  send: (text: string, action?: string) => Promise<Result>;
  upload?: (form: FormData) => Promise<Result>;
  startAction?: string;
  request?: { goal: string };
  /** Draft starters only. The user can edit, discard, or send the resulting question. */
  suggestions?: readonly string[];
  starterHints?: { choose: string; editing: string };
  empty?: ReactNode;
  placeholder?: string;
  className?: string;
  onUpdate?: () => void;
}) {
  const t = useTranslations("chat");
  const locale = useLocale() as Locale;
  const id = useId();
  const [entries, setEntries] = useState<Entry[]>([]);
  const updated = useRef(onUpdate);
  const [status, setStatus] = useState<Status>("connecting");
  const [text, setText] = useState("");
  const composer = useRef<HTMLTextAreaElement>(null);
  const draft = useRef("");
  const change = useCallback((next: string) => {
    draft.current = next;
    setText(next);
  }, []);
  const [error, setError] = useState<string | null>(null);
  const [unsent, setUnsent] = useState("");
  const [pending, start] = useTransition();
  const active = useRef(false);
  const handled = useRef<typeof request>(undefined);
  const end = useRef<HTMLDivElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const started = useRef(false);

  const deliver = useCallback(
    (value: string, action?: string) => {
      if (active.current) return false;
      active.current = true;
      setError(null);
      const localId = `local-${Date.now()}`;
      if (value) {
        setEntries((current) => [
          ...current,
          {
            id: localId,
            from: "user",
            text: value,
            buttons: [],
            at: new Date().toISOString(),
            pending: true,
          },
        ]);
      }
      start(async () => {
        try {
          const result = await send(value, action);
          if (result.ok) {
            setUnsent((previous) => (previous.trim() === value ? "" : previous));
            return;
          }
          setError(notice(locale, result.problem));
        } catch {
          setError(notice(locale));
        } finally {
          active.current = false;
        }
        setEntries((current) => current.filter((item) => item.id !== localId || !item.pending));
        // Only typed text is a recoverable draft. Never replay a button action.
        if (!action && value) {
          if (draft.current) setUnsent(value);
          else change(value);
        }
      });
      return true;
    },
    [send, locale, change],
  );

  useEffect(() => {
    if (!request || request === handled.current) return;
    // Wait for the dialog to mount. A closed or replaced dialog must not send the request.
    let cancelled = false;
    queueMicrotask(() => {
      if (cancelled) return;
      handled.current = request;
      if (!deliver(request.goal)) {
        setUnsent(request.goal);
        setError(t("busy"));
      }
    });
    return () => {
      cancelled = true;
    };
  }, [request, deliver, t]);

  useEffect(() => {
    let stopped = false;
    let socket: WebSocket | null = null;
    let retry = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const controller = new AbortController();
    function reconnect() {
      if (stopped) return;
      setStatus("offline");
      retry++;
      timer = setTimeout(open, Math.min(30_000, 1000 * 2 ** retry));
    }

    function absorb(items: Entry[], initial: boolean) {
      setEntries((current) => merge(current, items));
      if (!initial && items.some((item) => item.from === "niroo")) updated.current?.();
      if (initial && !items.length && startAction && !started.current) {
        started.current = true;
        deliver("", startAction);
      }
    }

    async function poll(ticket: Ticket) {
      let cursor: string | null = null;
      while (!stopped) {
        try {
          const url = cursor
            ? `${ticket.poll_url}?after=${encodeURIComponent(cursor)}`
            : ticket.poll_url;
          const response = await fetch(url, {
            headers: { Authorization: `Ticket ${ticket.ticket}` },
            cache: "no-store",
            signal: controller.signal,
          });
          if (response.status === 401 || response.status === 403) return reconnect();
          if (!response.ok) throw new Error(String(response.status));
          const data = (await response.json()) as { items: Entry[]; cursor: string };
          if (stopped) return;
          setStatus("polling");
          absorb(data.items, cursor === null);
          cursor = data.cursor;
          retry = 0;
        } catch {
          return reconnect();
        }
      }
    }

    async function open() {
      if (stopped) return;
      setStatus("connecting");
      let result: Result<Ticket>;
      try {
        result = await connect();
      } catch {
        return reconnect();
      }
      if (stopped) return;
      if (!result.ok) return reconnect();
      const ticket = result.data;
      let opened = false;
      try {
        socket = new WebSocket(ticket.ws_url);
      } catch {
        void poll(ticket);
        return;
      }
      socket.onopen = () => {
        if (stopped) return;
        opened = true;
        socket?.send(JSON.stringify({ ticket: ticket.ticket }));
      };
      socket.onmessage = (event) => {
        if (stopped) return;
        let data: { type: string; items?: Entry[] };
        try {
          data = JSON.parse(String(event.data));
          if (!data || (data.items !== undefined && !Array.isArray(data.items))) throw new Error();
        } catch {
          socket?.close();
          return;
        }
        if (data.type === "history") {
          setStatus("live");
          retry = 0;
          absorb(data.items ?? [], true);
        } else if (data.type === "messages") {
          absorb(data.items ?? [], false);
        }
      };
      socket.onclose = () => {
        if (stopped) return;
        if (!opened) {
          void poll(ticket);
          return;
        }
        reconnect();
      };
    }

    void open();
    return () => {
      stopped = true;
      clearTimeout(timer);
      controller.abort();
      socket?.close();
    };
  }, [connect, deliver, startAction]);

  useEffect(() => {
    updated.current = onUpdate;
  }, [onUpdate]);

  useEffect(() => {
    const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
    end.current?.scrollIntoView?.({ behavior: reduce ? "instant" : "smooth", block: "end" });
  }, [entries.length]);

  function submit(event: FormEvent) {
    event.preventDefault();
    const value = text.trim();
    if (value && !pending && deliver(value)) change("");
  }

  function attach(selected: File | undefined) {
    if (!selected || !upload || active.current) return;
    active.current = true;
    setError(null);
    const form = new FormData();
    form.append("file", selected);
    start(async () => {
      try {
        const result = await upload(form);
        if (!result.ok) {
          const status = result.problem.status;
          setError(
            status === 413 || status === 415 ? t("uploadRejected") : notice(locale, result.problem),
          );
        }
      } catch {
        setError(notice(locale));
      } finally {
        active.current = false;
        if (file.current) file.current.value = "";
      }
    });
  }

  const last = entries.at(-1);
  const starters = !pending && !text && !unsent ? suggestions : undefined;
  const hint = starters?.length
    ? starterHints?.choose
    : text && !pending
      ? starterHints?.editing
      : null;

  return (
    <section
      className={`flex min-w-0 flex-col overflow-x-hidden overflow-y-auto rounded-card border border-line bg-surface shadow-soft ${className ?? "min-h-[26rem]"}`}
    >
      <div className="flex items-center gap-2 border-b border-line px-4 py-3">
        <NirooMark size={26} />
        <span className="font-bold">{t("title")}</span>
        <span className="ms-auto flex items-center gap-1.5 text-xs text-muted" aria-live="polite">
          <span
            className={`size-2 rounded-full ${status === "live" || status === "polling" ? "bg-success" : status === "offline" ? "bg-red-copper" : "animate-pulse bg-copper"}`}
          />
          {t(`status.${status}`)}
        </span>
      </div>
      <div
        className="flex min-h-0 flex-1 flex-col gap-2.5 overflow-y-auto bg-bg/50 p-4"
        aria-live="polite"
        aria-relevant="additions"
      >
        {!entries.length && empty ? (
          <div className="my-auto">
            {empty}
            {hint ? (
              <p className="mx-auto mt-3 max-w-[18rem] text-center text-sm leading-6 text-muted">
                {hint}
              </p>
            ) : null}
          </div>
        ) : null}
        {entries.map((entry) => {
          const mine = entry.from === "user";
          return (
            <div
              key={entry.id}
              data-from={mine ? "user" : "niroo"}
              className={`flex animate-pop flex-col gap-1.5 ${mine ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[88%] [overflow-wrap:anywhere] whitespace-pre-line rounded-xl px-4 py-2.5 leading-8 ${
                  mine
                    ? "rounded-ee-md bg-fg text-bg"
                    : "rounded-es-md border border-line bg-surface"
                } ${entry.pending ? "opacity-70" : ""}`}
              >
                {entry.text}
                <time
                  className={`mt-0.5 block text-end text-[11px] ${mine ? "text-white/60 dark:text-muted" : "text-muted"}`}
                  dateTime={entry.at}
                >
                  {formatTime(entry.at, locale)}
                </time>
              </div>
              {!mine && entry.buttons.length && entry === last ? (
                <div className="flex max-w-[88%] flex-col gap-1.5">
                  {entry.buttons.map((row, index) => (
                    <div key={index} className="flex flex-wrap gap-1.5">
                      {row.map((button) =>
                        button.url ? (
                          <a
                            key={button.text}
                            href={button.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex min-h-11 max-w-full items-center gap-1 rounded-full border border-sky/50 [overflow-wrap:anywhere] px-3.5 py-1.5 text-sm font-semibold text-accent"
                          >
                            {button.text}
                            <ExternalLink className="size-3.5" aria-hidden />
                          </a>
                        ) : (
                          <button
                            key={button.text}
                            type="button"
                            disabled={pending}
                            onClick={() => deliver(button.text, button.data)}
                            className="min-h-11 max-w-full rounded-full border border-violet/50 [overflow-wrap:anywhere] bg-violet/8 px-3.5 py-1.5 text-sm font-semibold text-violet-700 transition hover:bg-violet/15 dark:text-violet"
                          >
                            {button.text}
                          </button>
                        ),
                      )}
                    </div>
                  ))}
                </div>
              ) : null}
            </div>
          );
        })}
        {pending ? (
          <div role="status" className="flex items-center gap-2" aria-label={t("typing")}>
            <NirooMark size={22} />
            <span className="flex gap-1 rounded-xl bg-fg/5 px-3.5 py-2.5">
              {[0, 1, 2].map((dot) => (
                <span
                  key={dot}
                  className="size-1.5 animate-bounce rounded-full bg-muted"
                  style={{ animationDelay: `${dot * 120}ms` }}
                />
              ))}
            </span>
          </div>
        ) : null}
        <div ref={end} />
      </div>
      {error ? (
        <p
          role="alert"
          className="mx-3 mb-2 flex items-center gap-2 rounded-control bg-red-copper/10 px-3 py-2 text-sm text-red-copper-700 dark:text-red-copper"
        >
          <CircleAlert className="size-4 shrink-0" aria-hidden />
          {error}
        </p>
      ) : null}
      {unsent && unsent !== text ? (
        <details className="mx-3 mb-2 rounded-control border border-line px-3 text-sm">
          <summary className="cursor-pointer py-2 font-semibold">{t("unsent")}</summary>
          <p
            className="max-h-24 overflow-y-auto whitespace-pre-line pb-2 [overflow-wrap:anywhere]"
            dir="auto"
          >
            {unsent}
          </p>
          <button
            type="button"
            className="mb-2 min-h-10 font-semibold underline underline-offset-4"
            onClick={() => {
              change(text ? text + "\n" + unsent : unsent);
              setUnsent("");
            }}
          >
            {text ? t("append") : t("restore")}
          </button>
        </details>
      ) : null}
      {starters?.length ? (
        <div className="grid max-h-[30dvh] shrink-0 gap-1.5 overflow-y-auto px-3 py-2">
          {starters.map((goal) => (
            <button
              type="button"
              key={goal}
              onClick={() => {
                if (draft.current || active.current) return;
                change(goal);
                composer.current?.focus();
              }}
              className="min-h-11 rounded-control border border-line px-3 py-2 text-start text-sm leading-6 hover:bg-surface-2 focus-visible:outline-2 focus-visible:outline-ring"
            >
              {goal}
            </button>
          ))}
        </div>
      ) : null}
      <form onSubmit={submit} className="flex shrink-0 items-end gap-2 border-t border-line p-3">
        {upload ? (
          <>
            <input
              ref={file}
              type="file"
              disabled={pending}
              accept=".pdf,.doc,.docx,image/jpeg,image/png,image/webp"
              className="peer sr-only"
              id={id + "-file"}
              onChange={(event) => attach(event.target.files?.[0])}
            />
            <label
              htmlFor={id + "-file"}
              className="peer-disabled:opacity-50 peer-focus-visible:outline-2 grid size-11 shrink-0 cursor-pointer place-items-center rounded-control text-muted hover:bg-fg/5 hover:text-fg"
              title={t("attach")}
            >
              <Paperclip className="size-5" aria-hidden />
              <span className="sr-only">{t("attach")}</span>
            </label>
          </>
        ) : null}
        <label htmlFor={id + "-text"} className="sr-only">
          {t("input")}
        </label>
        <textarea
          ref={composer}
          id={id + "-text"}
          rows={1}
          value={text}
          onChange={(event) => change(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              event.currentTarget.form?.requestSubmit();
            }
          }}
          placeholder={placeholder ?? t("placeholder")}
          className="max-h-36 min-h-11 min-w-0 flex-1 [field-sizing:content] resize-none rounded-control border border-line bg-bg px-3.5 py-2.5 leading-7"
        />
        <Button
          type="submit"
          variant="primary"
          size="icon"
          className="size-11"
          disabled={pending || !text.trim()}
          aria-label={t("send")}
        >
          <SendHorizontal className="size-5 rtl:-scale-x-100" aria-hidden />
        </Button>
      </form>
    </section>
  );
}
