import { MINI_LINK } from "./mini";

/** A page of this site to go to after signing in; anything else becomes the home page. */
export function safeReturnTo(value: string | null | undefined): string {
  // The URL parser drops tabs and newlines and reads a backslash as "/", so it decides.
  const own = "http://own.invalid";
  if (
    typeof value !== "string" ||
    !value.startsWith("/") ||
    value.startsWith("//") ||
    /[\\\t\r\n]/.test(value)
  )
    return "/";
  return URL.canParse(value, own) && new URL(value, own).origin === own ? value : "/";
}

/** An explicit language switch takes precedence over the previous page and cookie. */
export function loginTarget(
  value: string | null | undefined,
  requested: string | null,
  preference?: string,
): { next: string; locale: "en" | "fa" } {
  const path = safeReturnTo(value);
  const prefix = path.match(/^\/(fa|en)(?=[/?#]|$)/)?.[1];
  const language = requested === "en" || requested === "fa" ? requested : (prefix ?? preference);
  const locale = language === "fa" ? "fa" : "en";
  if (/^(?:\/(?:fa|en))?\/(?:login|auth\/(?:login|callback))\/?(?=[?#]|$)/.test(path)) {
    return { next: locale === "fa" ? "/fa" : "/", locale };
  }
  // A Mini App callback is a fixed route outside the locale tree.
  if (path === MINI_LINK || prefix === locale) return { next: path, locale };
  const rest = prefix ? path.slice(3) : path;
  const local = rest.startsWith("/") ? rest : "/" + rest;
  const next = safeReturnTo(local);
  return { locale, next: locale === "fa" ? "/fa" + (next === "/" ? "" : next) : next };
}
