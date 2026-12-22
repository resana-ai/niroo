"use client";

import { ArrowUpDown, CornerDownLeft, X } from "lucide-react";
import { menuLinks } from "@/lib/copilot-launcher";

import {
  type KeyboardEvent,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  useSyncExternalStore,
} from "react";

type Lang = "fa" | "en";

/** A page the person can jump to from the menu. */
export interface PaletteLink {
  href: string;
  label: string;
}

interface Option {
  kind: "ask" | "link";
  label: string;
  value: string;
  typed?: boolean;
}

const OPEN = "resana:command-menu";

/** Opens the command menu from anywhere on the page (the top-bar field uses it). */
export function openCommandMenu(): void {
  window.dispatchEvent(new Event(OPEN));
}

const TEXT: Record<Lang, Record<string, string>> = {
  en: {
    title: "Command menu",
    field: "Jump to a page…",
    fieldAsk: "Ask Copilot or jump to a page…",
    fieldShort: "Jump to…",
    fieldAskShort: "Ask Copilot…",
    placeholder: "Type a page name…",
    placeholderAsk: "Find a review or page…",
    ask: "Ask Resana Copilot",
    goto: "Go to",
    empty: "Nothing matches. Try another word.",
    move: "to move",
    run: "to choose",
    close: "to close",
    note: "Copilot works across your products with your permissions",
  },
  fa: {
    title: "جست‌وجو و دستیار",
    field: "رفتن به یک صفحه…",
    fieldAsk: "از دستیار بپرسید یا نام صفحه را بنویسید…",
    fieldShort: "برو به…",
    fieldAskShort: "از دستیار بپرسید…",
    placeholder: "نام صفحه را بنویسید…",
    placeholderAsk: "جست‌وجوی گزارش یا صفحه…",
    ask: "از دستیار رسانا بپرسید",
    goto: "برو به",
    empty: "چیزی پیدا نشد. کلمه‌ی دیگری را امتحان کنید.",
    move: "جابه‌جایی",
    run: "انتخاب",
    close: "بستن",
    note: "دستیار با دسترسی شما در همه‌ی محصولات کار می‌کند",
  },
};

function Glyph({ className, d }: { className: string; d: string[] }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.75"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      {d.map((path) => (
        <path key={path} d={path} />
      ))}
    </svg>
  );
}

const SPARK = [
  "M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z",
  "M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z",
];
const SEARCH = ["M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16z", "M21 21l-4.3-4.3"];
const PAGE = ["M5 12h14", "M13 6l6 6-6 6"];

const still = () => () => {};

/** "⌘K" on Apple keyboards and "Ctrl K" everywhere else, without a hydration mismatch. */
function useShortcut(): string {
  return useSyncExternalStore(
    still,
    () => (/Mac|iPhone|iPad/.test(navigator.platform) ? "⌘K" : "Ctrl K"),
    () => "⌘K",
  );
}

/**
 * The command field in the top bar or the sidebar. It looks like a search box and opens the
 * command menu; `short` fits a narrow sidebar, and on phones (`compact`) it is one icon button.
 */
export function CommandField({
  locale,
  copilot,
  compact = false,
  short = false,
}: {
  locale: string;
  copilot: boolean;
  compact?: boolean;
  short?: boolean;
}) {
  const text = TEXT[locale === "fa" ? "fa" : "en"];
  const shortcut = useShortcut();
  const label = copilot ? text.fieldAsk : text.field;
  const shown = short ? (copilot ? text.fieldAskShort : text.fieldShort) : label;
  const icon = copilot ? (
    <Glyph className="rcp-spark" d={SPARK} />
  ) : (
    <Glyph className="rcp-glyph" d={SEARCH} />
  );
  if (compact) {
    return (
      <button
        type="button"
        className="rcp-compact"
        onClick={openCommandMenu}
        aria-haspopup="dialog"
        aria-label={label}
      >
        <Glyph className="rcp-glyph" d={SEARCH} />
      </button>
    );
  }
  return (
    <button
      type="button"
      className="rcp-field"
      onClick={openCommandMenu}
      aria-haspopup="dialog"
      aria-label={label}
    >
      {icon}
      <span className="rcp-field-text">{shown}</span>
      <kbd className="rcp-kbd">{shortcut}</kbd>
    </button>
  );
}

/**
 * One menu behind ⌘K / Ctrl+K on every screen: jump to a page, and, on the Resana Hire Stack
 * (`url` is Core's copilot), hand a question to Resana Copilot, the stack's AI agent that works
 * across all the hiring products with the person's permissions. Its styles live in
 * `styles/command.css`: this app's Content-Security-Policy allows no inline style elements.
 */
export function CommandPalette({
  url,
  locale,
  links = [],
  onNavigate,
}: {
  url?: string | null;
  product: string;
  locale: string;
  links?: PaletteLink[];
  onNavigate?: (href: string) => void;
}) {
  const lang: Lang = locale === "fa" ? "fa" : "en";
  const rtl = lang === "fa";
  const text = TEXT[lang];
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const dismiss = useRef<HTMLButtonElement>(null);
  const opener = useRef<HTMLElement | null>(null);
  const titleId = useId();
  const listId = useId();
  const typed = query.trim();

  const groups = useMemo(() => {
    const needle = typed.toLocaleLowerCase(lang);
    const seen = new Set<string>();
    const pages: Option[] = links
      .filter((link) => !seen.has(link.href) && seen.add(link.href))
      .filter((link) => !needle || link.label.toLocaleLowerCase(lang).includes(needle))
      .slice(0, typed ? 6 : 9)
      .map((link) => ({ kind: "link", label: link.label, value: link.href }));
    const asks: Option[] = menuLinks(url, lang)
      .filter((row) => row.label.toLocaleLowerCase(lang).includes(needle))
      .map((row) => ({ kind: "ask", label: row.label, value: row.href }));
    const ordered = typed
      ? [
          { key: "goto", label: text.goto, items: pages },
          { key: "ask", label: text.ask, items: asks },
        ]
      : [
          { key: "ask", label: text.ask, items: asks },
          { key: "goto", label: text.goto, items: pages },
        ];
    let offset = 0;
    return ordered
      .filter((group) => group.items.length > 0)
      .map((group) => {
        const placed = { ...group, offset };
        offset += group.items.length;
        return placed;
      });
  }, [links, url, lang, typed, text]);
  const options = useMemo(() => groups.flatMap((group) => group.items), [groups]);

  const close = useCallback(() => {
    setOpen(false);
    setQuery("");
    opener.current?.focus();
    opener.current = null;
  }, []);

  const show = useCallback(() => {
    opener.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    setActive(0);
    setOpen(true);
  }, []);

  const choose = useCallback(
    (option: Option | undefined) => {
      if (!option) return;
      if (option.kind === "ask" && url) {
        window.open(option.value, "_blank", "noopener,noreferrer");
      } else if (option.kind === "link") {
        if (onNavigate) onNavigate(option.value);
        else window.location.assign(option.value);
      }
      close();
    },
    [url, onNavigate, close],
  );

  useEffect(() => {
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.isComposing) return;
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        if (open) close();
        else show();
      } else if (event.key === "Escape" && open) {
        close();
      }
    };
    window.addEventListener("keydown", onKey);
    window.addEventListener(OPEN, show);
    return () => {
      window.removeEventListener("keydown", onKey);
      window.removeEventListener(OPEN, show);
    };
  }, [open, close, show]);

  useEffect(() => {
    if (open) input.current?.focus();
  }, [open]);

  useEffect(() => {
    if (open)
      document.getElementById(`${listId}-${active}`)?.scrollIntoView?.({ block: "nearest" });
  }, [open, active, listId]);

  const onInputKey = (event: KeyboardEvent<HTMLInputElement>) => {
    // The IME owns Enter and the arrow keys until the composition is committed.
    if (event.nativeEvent.isComposing) return;
    if ((event.key === "Home" || event.key === "End") && !typed && options.length) {
      event.preventDefault();
      setActive(event.key === "Home" ? 0 : options.length - 1);
    } else if (event.key === "ArrowDown" && options.length) {
      event.preventDefault();
      setActive((index) => (index + 1) % options.length);
    } else if (event.key === "ArrowUp" && options.length) {
      event.preventDefault();
      setActive((index) => (index - 1 + options.length) % options.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      choose(options[Math.min(active, options.length - 1)]);
    }
  };

  return (
    <div className="rcp">
      {open ? (
        <div
          className="rcp-scrim"
          role="presentation"
          onMouseDown={(event) => event.target === event.currentTarget && close()}
        >
          <div
            className="rcp-panel"
            role="dialog"
            aria-modal="true"
            aria-labelledby={titleId}
            dir={rtl ? "rtl" : "ltr"}
            onKeyDown={(event) => {
              if (event.key !== "Tab" || event.nativeEvent.isComposing) return;
              event.preventDefault();
              if (event.target === input.current) dismiss.current?.focus();
              else input.current?.focus();
            }}
          >
            <h2 id={titleId} className="rcp-sr">
              {text.title}
            </h2>
            <div className="rcp-input-row">
              {url ? (
                <Glyph className="rcp-spark" d={SPARK} />
              ) : (
                <Glyph className="rcp-glyph" d={SEARCH} />
              )}
              <input
                ref={input}
                className="rcp-input"
                role="combobox"
                aria-expanded="true"
                aria-autocomplete="list"
                value={query}
                onChange={(event) => {
                  setQuery(event.target.value);
                  setActive(0);
                }}
                onKeyDown={onInputKey}
                placeholder={url ? text.placeholderAsk : text.placeholder}
                aria-label={url ? text.placeholderAsk : text.placeholder}
                aria-controls={listId}
                aria-activedescendant={options.length ? `${listId}-${active}` : undefined}
                maxLength={2000}
                dir="auto"
              />
              <button
                ref={dismiss}
                type="button"
                className="rcp-close"
                aria-label={rtl ? "بستن جست‌وجو" : "Close search"}
                onClick={close}
              >
                <X size={18} aria-hidden />
              </button>
            </div>
            <div className="rcp-body" id={listId} role="listbox" aria-label={text.title}>
              {options.length === 0 ? <p className="rcp-empty">{text.empty}</p> : null}
              {groups.map((group) => (
                <div key={group.key} role="group" aria-label={group.label}>
                  <p className="rcp-label" aria-hidden="true">
                    {group.label}
                  </p>
                  <ul className="rcp-list" role="presentation">
                    {group.items.map((option, position) => {
                      const index = group.offset + position;
                      return (
                        <li key={`${option.kind}-${option.value}`} role="presentation">
                          <button
                            type="button"
                            role="option"
                            tabIndex={-1}
                            id={`${listId}-${index}`}
                            aria-selected={index === active}
                            data-kind={option.kind}
                            className="rcp-option"
                            onMouseEnter={() => setActive(index)}
                            onClick={() => choose(option)}
                          >
                            <Glyph className="rcp-icon" d={option.kind === "ask" ? SPARK : PAGE} />
                            <span className="rcp-text" dir="auto">
                              {option.label}
                            </span>
                            <span className="rcp-enter" aria-hidden="true">
                              <CornerDownLeft size={15} aria-hidden />
                            </span>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              ))}
            </div>
            <div className="rcp-foot">
              <span>
                <kbd className="rcp-kbd">
                  <ArrowUpDown size={14} aria-hidden />
                  <span className="sr-only">↑↓</span>
                </kbd>
                {text.move}
              </span>
              <span>
                <kbd className="rcp-kbd">
                  <CornerDownLeft size={14} aria-hidden />
                  <span className="sr-only">Enter</span>
                </kbd>
                {text.run}
              </span>
              <span>
                <kbd className="rcp-kbd">Esc</kbd>
                {text.close}
              </span>
              {url ? <span className="rcp-note">{text.note}</span> : null}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
