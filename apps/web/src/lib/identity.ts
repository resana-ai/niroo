import { env } from "./env";
import { endRenewal, shareRenewal } from "./renewal";
import { safeReturnTo } from "./return-to";
import type { TokenResponse } from "./session";

export class IdentityError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
  ) {
    super(`identity ${status} ${code}`);
  }
}

async function token(form: Record<string, string>): Promise<TokenResponse> {
  const response = await fetch(`${env.identityUrl}/oauth/token`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      Authorization: `Basic ${btoa(`${env.clientId}:${env.clientSecret}`)}`,
    },
    body: new URLSearchParams(form),
    signal: AbortSignal.timeout(10_000),
    cache: "no-store",
  });
  const body = (await response.json().catch(() => ({}))) as Partial<TokenResponse> & {
    error?: string;
  };
  if (!response.ok || !body.access_token || !body.refresh_token || !body.expires_in) {
    throw new IdentityError(response.status, body.error ?? "invalid_response");
  }
  return {
    access_token: body.access_token,
    refresh_token: body.refresh_token,
    expires_in: body.expires_in,
  };
}

/** Core is there to sign in with; asked before the browser is sent away. */
export function identityAnswers(): Promise<boolean> {
  return fetch(`${env.identityUrl}/.well-known/openid-configuration`, {
    cache: "no-store",
    signal: AbortSignal.timeout(5000),
  }).then(
    (response) => response.ok,
    () => false,
  );
}

/** Core refused the token itself; any other failure (Core down or busy) is no reason to sign out. */
export function refused(error: unknown): boolean {
  return error instanceof IdentityError && error.status < 500 && error.status !== 429;
}

export function signInFailed(next: string, locale?: string): URL {
  const prefix = locale === "fa" || /^\/fa(?=[/?#]|$)/.test(next) ? "/fa" : "";
  const params = new URLSearchParams({ error: "signin", next: safeReturnTo(next) });
  return new URL(`${prefix}/login?${params}`, env.publicUrl);
}

export function redirectUri(): string {
  return `${env.publicUrl}/auth/callback`;
}

export function exchangeCode(code: string, verifier: string): Promise<TokenResponse> {
  return token({
    grant_type: "authorization_code",
    code,
    code_verifier: verifier,
    redirect_uri: redirectUri(),
  });
}

export function miniAppTokens(initData: string): Promise<TokenResponse> {
  return token({ grant_type: "urn:niroo:params:oauth:grant-type:mini-app", init_data: initData });
}

export async function linkMessenger(accessToken: string, initData: string): Promise<boolean> {
  const response = await fetch(`${env.identityUrl}/v1/messenger-accounts`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
    body: JSON.stringify({ init_data: initData }),
    cache: "no-store",
  }).catch(() => null);
  return response?.status === 201;
}

export async function refreshTokens(refreshToken: string): Promise<TokenResponse> {
  const credentials = await shareRenewal(refreshToken, async () => {
    try {
      return await token({ grant_type: "refresh_token", refresh_token: refreshToken });
    } catch (error) {
      if (refused(error)) return null;
      throw error;
    }
  });
  if (!credentials) throw new IdentityError(400, "invalid_grant");
  return credentials;
}

/** Ends the whole family of this refresh token. Core answers 401 to a client without its secret. */
export async function revoke(refreshToken: string): Promise<void> {
  await endRenewal(refreshToken).catch(() => undefined);
  await fetch(`${env.identityUrl}/oauth/revoke`, {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      Authorization: `Basic ${btoa(`${env.clientId}:${env.clientSecret}`)}`,
    },
    body: new URLSearchParams({ token: refreshToken, token_type_hint: "refresh_token" }),
    cache: "no-store",
    signal: AbortSignal.timeout(3000),
  }).catch(() => undefined);
}

/** Core's own sign-out, or null where the identity service has none (the bundled one). */
export async function signOutPage(): Promise<URL | null> {
  const known = (await fetch(`${env.identityUrl}/.well-known/openid-configuration`, {
    cache: "no-store",
    signal: AbortSignal.timeout(3000),
  })
    .then((response) => (response.ok ? response.json() : {}))
    .catch(() => ({}))) as { end_session_endpoint?: string };
  if (!known.end_session_endpoint) return null;
  const page = new URL(`${env.identityPublicUrl}/oauth/logout`);
  page.search = new URLSearchParams({
    client_id: env.clientId,
    post_logout_redirect_uri: env.publicUrl,
  }).toString();
  return page;
}
