const ALLOWED = /^\/(?:hires|candidates|approvals|activity|settings)(?:[/?#]|$)/;
export const MINI_HOME = "/approvals";
export const MINI_LINK = "/auth/mini/link";

export function launchData(hash: string): string | null {
  const params = new URLSearchParams(hash.replace(/^#/, ""));
  const data = params.get("tgWebAppData");
  return data && data.length >= 10 ? data : null;
}

/** A manual sign-in may resume the intended page. Launch data stays out of URLs. */
export function miniLogin(search: string, locale: string): string {
  const next = miniTarget(new URLSearchParams(search).get("to"));
  return (
    "/auth/login?" + new URLSearchParams({ next, locale: locale === "fa" ? "fa" : "en" }).toString()
  );
}

export function miniTarget(value: string | null | undefined): string {
  if (!value || value.startsWith("//") || value.includes("\\") || !ALLOWED.test(value)) {
    return MINI_HOME;
  }
  return value;
}
