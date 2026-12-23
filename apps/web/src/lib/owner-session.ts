import "server-only";
import { env } from "./env";
import { SESSION_TTL, type Session, sessionFromTokens, type TokenResponse } from "./session";

export async function ownerSession(
  tokens: TokenResponse,
): Promise<{ session: Session; business: boolean }> {
  const session = sessionFromTokens(tokens);
  // A rolling API restart should not send an existing owner back through onboarding.
  let me: { businesses?: { business_id?: string; id?: string }[] } | null = null;
  for (const delay of [0, 300, 900, 1800]) {
    if (delay) await new Promise((resolve) => setTimeout(resolve, delay));
    const response = await fetch(`${env.apiUrl}/v1/me`, {
      headers: { Authorization: `Bearer ${session.accessToken}` },
      cache: "no-store",
      signal: AbortSignal.timeout(3000),
    }).catch(() => null);
    if (!response || [502, 503, 504].includes(response.status)) continue;
    if (response.ok) me = await response.json().catch(() => null);
    break;
  }
  const businesses = (me?.businesses ?? []) as { business_id?: string; id?: string }[];
  const first = businesses[0]?.business_id ?? businesses[0]?.id;
  if (first) session.business = first;
  return { session, business: Boolean(first) };
}

export function sessionCookie() {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: env.secureCookies,
    path: "/",
    maxAge: SESSION_TTL,
  };
}
