import { type NextRequest, NextResponse } from "next/server";
import { routing } from "@/i18n/routing";
import { pkceChallenge, randomToken } from "@/lib/crypto";
import { env } from "@/lib/env";
import { identityAnswers, redirectUri, signInFailed } from "@/lib/identity";
import { loginTarget } from "@/lib/return-to";
import { FLOW_COOKIE, sealFlow } from "@/lib/session";

export async function GET(request: NextRequest) {
  const verifier = randomToken(48);
  const state = randomToken(16);
  const nonce = randomToken(16);
  const { next, locale } = loginTarget(
    request.nextUrl.searchParams.get("next"),
    request.nextUrl.searchParams.get("locale"),
    request.cookies.get("niroo_locale")?.value ?? routing.defaultLocale,
  );
  if (!(await identityAnswers())) return NextResponse.redirect(signInFailed(next, locale));
  const authorize = new URL(`${env.identityPublicUrl}/oauth/authorize`);
  authorize.search = new URLSearchParams({
    response_type: "code",
    client_id: env.clientId,
    redirect_uri: redirectUri(),
    // Standalone identity grants these by default. Core v2 grants the requested subset.
    scope: [
      "openid profile phone offline_access",
      "niroo.hires:read niroo.hires:write niroo.candidates:read niroo.candidates:write",
      "niroo.interviews:read niroo.interviews:write niroo.decisions:write niroo.approvals:write",
      "niroo.settings:read niroo.settings:write niroo.billing:write niroo.exports:write",
      "core.ai:use core.agents:write core.approvals:write",
    ].join(" "),
    state,
    nonce,
    code_challenge: await pkceChallenge(verifier),
    code_challenge_method: "S256",
    ui_locales: locale,
  }).toString();
  const response = NextResponse.redirect(authorize);
  response.headers.set("Referrer-Policy", "no-referrer");
  response.headers.set("Cache-Control", "private, no-store");
  response.cookies.set(
    FLOW_COOKIE,
    await sealFlow({ verifier, state, nonce, next, locale }, env.sessionSecret),
    {
      httpOnly: true,
      sameSite: "lax",
      secure: env.secureCookies,
      path: "/auth",
      maxAge: 900,
    },
  );
  return response;
}
