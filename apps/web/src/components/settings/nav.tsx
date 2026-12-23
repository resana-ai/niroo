"use client";

import { cx } from "@resana/ui/cx";
import {
  Bell,
  Bot,
  Brain,
  CalendarClock,
  ChevronDown,
  CreditCard,
  MessageSquareText,
  Puzzle,
  Radio,
  Store,
  Users,
  UsersRound,
  Webhook,
} from "lucide-react";
import { useId, useRef, useState } from "react";
import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";

const SECTIONS = [
  { key: "business", icon: Store },
  { key: "autonomy", icon: Bot },
  { key: "availability", icon: CalendarClock },
  { key: "templates", icon: MessageSquareText },
  { key: "channels", icon: Radio },
  { key: "companion", icon: Puzzle },
  { key: "notifications", icon: Bell },
  { key: "members", icon: Users },
  { key: "pool", icon: UsersRound },
  { key: "webhooks", icon: Webhook },
  { key: "billing", icon: CreditCard },
  { key: "memory", icon: Brain },
] as const;

export function SettingsNav({ owner, companion }: { owner: boolean; companion: boolean }) {
  const t = useTranslations("settings.nav");
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const toggle = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const sections = SECTIONS.filter(
    ({ key }) => (owner || key === "notifications") && (companion || key !== "companion"),
  );
  const current = sections.find(({ key }) => pathname === `/settings/${key}`);
  const Icon = current?.icon;
  return (
    <nav
      aria-label={t("label")}
      className="min-w-0"
      onKeyDown={(event) => {
        if (open && event.key === "Escape") {
          event.preventDefault();
          event.stopPropagation();
          setOpen(false);
          toggle.current?.focus();
        }
      }}
    >
      <button
        ref={toggle}
        type="button"
        aria-controls={menuId}
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        className="flex min-h-11 w-full items-center gap-2.5 rounded-control border border-line bg-surface px-3 py-2 text-start text-sm font-medium lg:hidden"
      >
        {Icon ? <Icon className="size-4 shrink-0" aria-hidden /> : null}
        <span className="sr-only">{t("label")} · </span>
        {current ? t(current.key) : t("label")}
        <ChevronDown aria-hidden className={cx("ms-auto size-4 shrink-0", open && "rotate-180")} />
      </button>
      <ul
        id={menuId}
        className={cx("mt-2 flex-col gap-1 lg:mt-0 lg:flex", open ? "flex" : "hidden")}
      >
        {sections.map(({ key, icon: Sign }) => {
          const href = `/settings/${key}`;
          const active = pathname === href;
          return (
            <li key={key}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                onClick={() => setOpen(false)}
                className={cx(
                  "flex min-h-11 items-center gap-2.5 rounded-control px-3 py-2 text-sm font-medium transition-colors",
                  active
                    ? "bg-surface text-fg shadow-soft"
                    : "text-muted hover:bg-fg/5 hover:text-fg",
                )}
              >
                <Sign className="size-4 shrink-0" aria-hidden />
                {t(key)}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
