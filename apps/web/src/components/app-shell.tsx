import { ReviewScope } from "@/components/panel-review";
import { Avatar } from "@resana/ui/avatar";
import {
  Activity,
  UsersRound,
  BookOpen,
  BriefcaseBusiness,
  ChartColumn,
  CircleCheck,
  House,
  LogOut,
  Plus,
  Settings,
} from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Wordmark } from "@/components/brand";
import { BusinessSwitcher } from "@/components/business-switcher";
import { CommandMenu } from "@/components/command-menu";
import { CommandField } from "@/components/command-palette";
import { NavLink } from "@/components/nav-link";
import { OwnerChat, OwnerChatButton } from "@/components/owner-chat";
import { ReadOnlyProvider } from "@/components/read-only";
import { LocaleSwitch } from "@/components/locale-switch";
import { ThemeToggle } from "@/components/theme-toggle";
import { Link } from "@/i18n/navigation";

export interface ShellBusiness {
  business_id: string;
  name: string;
  role: string;
  powers?: string[];
}

export function AppShell({
  user,
  businesses,
  current,
  pending,
  locale,
  copilotUrl = null,
  children,
}: {
  user: { name: string; phone: string };
  businesses: ShellBusiness[];
  current: string | undefined;
  pending: number;
  locale: string;
  /** Core's copilot on the Resana Hire Stack; the command menu then also asks Resana Copilot. */
  copilotUrl?: string | null;
  children: ReactNode;
}) {
  const t = useTranslations("nav");
  const icon = "size-5";
  const membership = businesses.find((b) => b.business_id === current);
  const viewer = membership?.role === "viewer";
  const planner = membership?.role === "owner" || membership?.powers?.includes("project");
  const planning = locale === "fa" ? "برنامه‌ریزی نیرو" : "Workforce planning";
  const pages = [
    { href: "/", label: t("home") },
    { href: "/hires", label: t("hires") },
    ...(planner ? [{ href: "/workforce", label: planning }] : []),
    ...(viewer ? [] : [{ href: "/hires/new", label: t("newHire") }]),
    { href: "/approvals", label: t("approvals") },
    { href: "/activity", label: t("activity") },
    { href: "/insights", label: t("insights") },
    { href: "/settings", label: t("settings") },
    { href: "/docs", label: locale === "fa" ? "راهنمای نیرو" : "Niroo guide" },
  ];
  return (
    <div className="workspace app-frame min-h-dvh lg:grid lg:h-dvh lg:grid-cols-[14rem_minmax(0,1fr)] lg:overflow-hidden">
      <aside className="chrome-scope hidden h-dvh flex-col gap-3 overflow-y-auto px-3 py-4 lg:flex">
        <Link href="/" className="px-2">
          <Wordmark />
        </Link>
        <BusinessSwitcher businesses={businesses} current={current} />
        {viewer ? (
          <p className="-mt-2 px-2 text-xs font-semibold text-accent">{t("viewOnly")}</p>
        ) : (
          <OwnerChatButton variant="side" />
        )}
        <nav className="flex flex-col gap-0.5" aria-label={t("label")}>
          <NavLink href="/" icon={<House className={icon} aria-hidden />}>
            {t("home")}
          </NavLink>
          <NavLink href="/hires" icon={<BriefcaseBusiness className={icon} aria-hidden />}>
            {t("hires")}
          </NavLink>
          {planner ? (
            <NavLink href="/workforce" icon={<UsersRound className={icon} aria-hidden />}>
              {planning}
            </NavLink>
          ) : null}
          <NavLink
            href="/approvals"
            icon={<CircleCheck className={icon} aria-hidden />}
            badge={pending}
          >
            {t("approvals")}
          </NavLink>
          <NavLink href="/activity" icon={<Activity className={icon} aria-hidden />}>
            {t("activity")}
          </NavLink>
          <NavLink href="/insights" icon={<ChartColumn className={icon} aria-hidden />}>
            {t("insights")}
          </NavLink>
          <NavLink
            href="/settings"
            match="/settings"
            icon={<Settings className={icon} aria-hidden />}
          >
            {t("settings")}
          </NavLink>
          <NavLink href="/docs" icon={<BookOpen className={icon} aria-hidden />}>
            {locale === "fa" ? "راهنمای نیرو" : "Niroo guide"}
          </NavLink>
        </nav>
        {viewer ? null : (
          <Link
            href="/hires/new"
            className="mt-2 inline-flex h-10 items-center justify-center gap-2 rounded-control border border-line text-sm font-medium hover:bg-chrome-hover"
          >
            <Plus className="size-5" aria-hidden />
            {t("newHire")}
          </Link>
        )}
        <div className="mt-auto flex flex-col gap-2 border-t border-line px-2 pt-4">
          <div className="flex items-center gap-3">
            <Avatar name={user.name || user.phone} size={36} />
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold">{user.name || t("owner")}</p>
              <p className="latin truncate text-xs text-muted">{user.phone}</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <LocaleSwitch locale={locale} />
            <ThemeToggle />
            <form action="/auth/logout" method="post" className="ms-auto">
              <button
                type="submit"
                className="inline-flex size-10 items-center justify-center rounded-control text-muted hover:bg-fg/5 hover:text-fg"
                aria-label={t("logout")}
                title={t("logout")}
              >
                <LogOut className="size-5 rtl:-scale-x-100" aria-hidden />
              </button>
            </form>
          </div>
        </div>
      </aside>
      <div className="flex min-h-dvh min-w-0 flex-col lg:min-h-0">
        <div className="app-sheet flex min-h-dvh flex-1 flex-col lg:min-h-0 lg:overflow-y-auto lg:rounded-2xl">
          <header className="workspace-top sticky top-0 z-30 flex h-14 shrink-0 items-center gap-2 border-b border-line bg-bg/85 px-4 backdrop-blur-xl lg:px-10">
            <Link href="/" className="lg:hidden">
              <Wordmark size={24} />
            </Link>
            <div className="hidden min-w-0 flex-1 lg:block">
              <CommandField locale={locale} copilot={Boolean(copilotUrl)} />
            </div>
            {viewer ? null : <OwnerChatButton variant="header" />}
            <div className="ms-auto flex items-center lg:hidden">
              <CommandField locale={locale} copilot={Boolean(copilotUrl)} compact />
              {viewer ? null : <OwnerChatButton variant="icon" />}
              <LocaleSwitch locale={locale} />
              <ThemeToggle />
              <form action="/auth/logout" method="post">
                <button
                  type="submit"
                  className="inline-flex size-10 items-center justify-center rounded-control text-muted"
                  aria-label={t("logout")}
                >
                  <LogOut className="size-5 rtl:-scale-x-100" aria-hidden />
                </button>
              </form>
            </div>
          </header>
          <main className="motion-page mx-auto w-full max-w-7xl flex-1 px-4 pb-28 pt-6 sm:px-6 lg:px-8 lg:pb-12 lg:pt-8">
            <ReadOnlyProvider value={viewer}>
              <ReviewScope href={copilotUrl}>{children}</ReviewScope>
            </ReadOnlyProvider>
          </main>
        </div>
        {viewer ? null : <OwnerChat />}
        <CommandMenu url={copilotUrl} locale={locale} links={pages} />
        <nav
          aria-label={t("label")}
          className="safe-bottom fixed inset-x-0 bottom-0 z-30 flex items-end gap-1 border-t border-line bg-bg/90 px-2 pt-1.5 backdrop-blur-xl lg:hidden"
        >
          <NavLink variant="tab" href="/" icon={<House className={icon} aria-hidden />}>
            {t("home")}
          </NavLink>
          <NavLink
            variant="tab"
            href="/hires"
            icon={<BriefcaseBusiness className={icon} aria-hidden />}
          >
            {t("hires")}
          </NavLink>
          {viewer ? null : (
            <Link
              href="/hires/new"
              aria-label={t("newHire")}
              className="mx-1 -mt-4 grid size-12 shrink-0 place-items-center rounded-full bg-fg text-bg ring-4 ring-bg"
            >
              <Plus className="size-6" aria-hidden />
            </Link>
          )}
          <NavLink
            variant="tab"
            href="/approvals"
            icon={<CircleCheck className={icon} aria-hidden />}
            badge={pending}
          >
            {t("approvals")}
          </NavLink>
          <NavLink
            variant="tab"
            href="/settings"
            match="/settings"
            icon={<Settings className={icon} aria-hidden />}
          >
            {t("settings")}
          </NavLink>
        </nav>
      </div>
    </div>
  );
}
