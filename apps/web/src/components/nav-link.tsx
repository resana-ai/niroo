"use client";

import { cx } from "@resana/ui/cx";
import { IconTile } from "@resana/ui/icon-tile";
import type { ComponentProps, ReactNode } from "react";
import { Link, usePathname } from "@/i18n/navigation";

export function NavLink({
  href,
  icon,
  children,
  badge,
  variant = "side",
  exact = false,
  match,
}: {
  href: ComponentProps<typeof Link>["href"];
  icon: ReactNode;
  children: ReactNode;
  badge?: number;
  variant?: "side" | "tab";
  exact?: boolean;
  match?: string;
}) {
  const pathname = usePathname();
  const target = match ?? (typeof href === "string" ? href : (href.pathname ?? "/"));
  const active =
    exact || target === "/"
      ? pathname === target
      : pathname === target || pathname.startsWith(`${target}/`);
  if (variant === "tab") {
    return (
      <Link
        href={href}
        aria-current={active ? "page" : undefined}
        className={cx(
          "relative flex flex-1 flex-col items-center gap-0.5 rounded-control py-1.5 text-[11px] font-semibold transition-colors",
          active ? "text-fg" : "text-muted",
        )}
      >
        <span
          className={cx(
            "relative grid size-8 place-items-center rounded-full",
            active && "bg-fg/8",
          )}
        >
          {icon}
          {badge ? (
            <span className="absolute -top-0.5 -end-1 grid min-w-4 place-items-center rounded-full bg-red-copper px-1 text-[10px] leading-4 text-white">
              {badge}
            </span>
          ) : null}
        </span>
        {children}
      </Link>
    );
  }
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={cx(
        "group relative flex h-10 items-center gap-3 rounded-[0.5625rem] px-3 text-[15px] font-medium transition-colors focus-visible:outline-chrome-accent",
        active
          ? "bg-chrome-active text-chrome"
          : "text-chrome-muted hover:bg-chrome-hover hover:text-chrome",
      )}
    >
      <span
        aria-hidden
        className={cx(
          "absolute inset-y-2 -start-3 w-[3px] rounded-e-full bg-chrome-accent transition-opacity",
          active ? "opacity-100" : "opacity-0",
        )}
      />
      {active ? (
        <IconTile size="sm" className="-ms-1">
          {icon}
        </IconTile>
      ) : (
        <span className="transition-transform duration-200 group-hover:scale-110">{icon}</span>
      )}
      <span className="flex-1">{children}</span>
      {badge ? (
        <span className="rounded-md bg-chrome-accent px-1.5 text-xs font-bold leading-5 text-ink-950">
          {badge}
        </span>
      ) : null}
    </Link>
  );
}
