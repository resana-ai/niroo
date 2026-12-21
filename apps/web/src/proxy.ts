import createMiddleware from "next-intl/middleware";
import { type NextRequest, NextResponse } from "next/server";
import { routing } from "./i18n/routing";
import { keepInternal } from "./lib/keep-internal";
import { env } from "./lib/env";
import { refreshTokens, refused, signInFailed } from "./lib/identity";
import { safeReturnTo } from "./lib/return-to";
import {
  readSession,
  SESSION_COOKIE,
  SESSION_HEADER,
  SESSION_TTL,
  sealSession,
  sessionFromTokens,
} from "./lib/session";

const intl = createMiddleware(routing);
export const NONCE_HEADER = "x-nonce";
const PRIVATE =
  /^\/(?:hires|workforce|candidates|approvals|activity|settings|start|invite|insights)(?:\/|$)/;

function contentSecurityPolicy(nonce: string, host: string): string {
  const development = process.env.NODE_ENV === "development";
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${development ? " 'unsafe-eval'" : ""}`,
    "style-src 'self'",
    `style-src-elem 'self' 'nonce-${nonce}'`,
    "style-src-attr 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self'",
    `connect-src 'self' ws://${host} wss://${host}`,
    "media-src 'self' blob:",
    "worker-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    // signing out is a form whose answer leads to Core
    `form-action 'self' ${new URL(env.identityPublicUrl).origin}`,
    "frame-ancestors 'none'",
    ...(env.secureCookies ? ["upgrade-insecure-requests"] : []),
  ].join("; ");
}

function cookieOptions() {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: env.secureCookies,
    path: "/",
    maxAge: SESSION_TTL,
  };
}

export default async function proxy(request: NextRequest) {
  const raw = request.nextUrl.pathname;
  const prefix = raw.match(/^\/(fa|en)(?=\/|$)/)?.[0] ?? "";
  const pathname = raw.slice(prefix.length) || "/";
  request.headers.delete("x-resana-return-to");
  const redirectStatus = request.method === "GET" || request.method === "HEAD" ? 307 : 303;
  const query = new URLSearchParams(request.nextUrl.searchParams);
  query.delete("_rsc");
  const destination = raw + (query.size ? "?" + query.toString() : "");
  if (pathname === "/login" && !query.get("flow") && !query.get("error")) {
    const login = new URL("/auth/login", env.publicUrl);
    if (prefix) login.searchParams.set("locale", prefix.slice(1));
    login.searchParams.set("next", safeReturnTo(query.get("next") ?? (prefix || "/")));
    return NextResponse.redirect(login, redirectStatus);
  }
  if (pathname === "/home") {
    const home = new URL(prefix || "/", env.publicUrl);
    home.search = query.toString();
    return NextResponse.redirect(home, redirectStatus);
  }
  request.headers.delete(SESSION_HEADER);
  const session = await readSession(request.cookies.get(SESSION_COOKIE)?.value, env.sessionSecret);
  const needsLogin = PRIVATE.test(pathname);
  if (!session && needsLogin) {
    const login = new URL("/auth/login", env.publicUrl);
    login.searchParams.set("next", destination);
    if (prefix) login.searchParams.set("locale", prefix.slice(1));
    return NextResponse.redirect(login, redirectStatus);
  }
  let sealed: string | null = null;
  let expired = false;
  let unavailable = false;
  if (session && session.expiresAt - 60 < Math.floor(Date.now() / 1000)) {
    try {
      const fresh = sessionFromTokens(await refreshTokens(session.refreshToken), session.business);
      sealed = await sealSession(fresh, env.sessionSecret);
      request.cookies.set(SESSION_COOKIE, sealed);
      request.headers.set(SESSION_HEADER, sealed);
    } catch (error) {
      if (refused(error)) expired = true;
      else unavailable = session.expiresAt < Math.floor(Date.now() / 1000);
    }
  }
  if (unavailable && needsLogin) {
    // Core did not answer: the session is kept, and the next try refreshes it
    return NextResponse.redirect(signInFailed(destination), redirectStatus);
  }
  if (expired && needsLogin) {
    const login = new URL("/auth/login", env.publicUrl);
    login.searchParams.set("next", destination);
    if (prefix) login.searchParams.set("locale", prefix.slice(1));
    const response = NextResponse.redirect(login, redirectStatus);
    response.cookies.delete(SESSION_COOKIE);
    return response;
  }
  if (session && !expired && (needsLogin || pathname === "/")) {
    request.headers.set("x-resana-return-to", destination);
  }
  const nonce = btoa(crypto.randomUUID());
  const policy = contentSecurityPolicy(nonce, request.headers.get("host") ?? request.nextUrl.host);
  request.headers.set(NONCE_HEADER, nonce);
  request.headers.set("Content-Security-Policy", policy);
  let response = intl(request);
  if (session && !expired && pathname === "/" && !response.headers.has("location")) {
    // next-intl may pass a prefixed route through unchanged. Explicitly rewrite both
    // roots, keeping its locale headers and cookie, plus the original query string.
    const dashboard = request.nextUrl.clone();
    dashboard.pathname = `${prefix || "/en"}/home`;
    response.headers.delete("x-middleware-next");
    response = NextResponse.rewrite(dashboard, { headers: response.headers });
  }
  response.headers.set("Content-Security-Policy", policy);
  if (sealed) response.cookies.set(SESSION_COOKIE, sealed, cookieOptions());
  if (expired) response.cookies.delete(SESSION_COOKIE);
  return keepInternal(response, request);
}

export const config = {
  matcher: [
    "/((?!auth/|bff/|reference/|healthz|_next/|_vercel/|robots\\.txt|sitemap\\.xml|.*\\.(?:ico|png|svg|jpg|jpeg|webp|avif|woff2|webmanifest)$).*)",
  ],
};
