import { seal, unseal } from "./crypto";

export const SESSION_COOKIE = "niroo_session";
export const SESSION_HEADER = "x-niroo-session";
export const FLOW_COOKIE = "niroo_login";
export const SESSION_TTL = 60 * 60 * 24 * 30;
export const MINI_COOKIE = "niroo_mini";

export interface Session {
  accessToken: string;
  refreshToken: string;
  expiresAt: number;
  sub: string;
  name: string;
  phone: string;
  business?: string;
}

export interface LoginFlow {
  verifier: string;
  state: string;
  nonce: string;
  next: string;
  locale: string;
}

export async function sealSession(session: Session, secret: string): Promise<string> {
  return seal({ ...session } as Record<string, unknown>, secret, SESSION_TTL);
}

export async function readSession(
  value: string | undefined,
  secret: string,
): Promise<Session | null> {
  if (!value) return null;
  const payload = await unseal<Session & { exp?: number }>(value, secret);
  if (!payload?.accessToken || !payload.refreshToken) return null;
  return {
    accessToken: payload.accessToken,
    refreshToken: payload.refreshToken,
    expiresAt: payload.expiresAt,
    sub: payload.sub,
    name: payload.name,
    phone: payload.phone,
    ...(payload.business ? { business: payload.business } : {}),
  };
}

export interface MiniLaunch {
  initData: string;
  to: string;
}

export async function sealMini(launch: MiniLaunch, secret: string): Promise<string> {
  return seal({ ...launch } as Record<string, unknown>, secret, 600);
}

export async function readMini(
  value: string | undefined,
  secret: string,
): Promise<MiniLaunch | null> {
  if (!value) return null;
  const payload = await unseal<MiniLaunch & { exp?: number }>(value, secret);
  if (!payload?.initData || !payload.to) return null;
  return { initData: payload.initData, to: payload.to };
}

export async function sealFlow(flow: LoginFlow, secret: string): Promise<string> {
  return seal({ ...flow } as Record<string, unknown>, secret, 900);
}

export async function readFlow(
  value: string | undefined,
  secret: string,
): Promise<LoginFlow | null> {
  if (!value) return null;
  const payload = await unseal<LoginFlow & { exp?: number }>(value, secret);
  if (!payload?.verifier || !payload.state) return null;
  return payload;
}

export function decodeClaims(jwt: string): Record<string, unknown> {
  const part = jwt.split(".")[1] ?? "";
  const json = atob(part.replace(/-/g, "+").replace(/_/g, "/"));
  const bytes = Uint8Array.from(json, (c) => c.charCodeAt(0));
  return JSON.parse(new TextDecoder().decode(bytes)) as Record<string, unknown>;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  expires_in: number;
}

export function sessionFromTokens(tokens: TokenResponse, business?: string): Session {
  const claims = decodeClaims(tokens.access_token);
  return {
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token,
    expiresAt: Math.floor(Date.now() / 1000) + tokens.expires_in,
    sub: String(claims.sub ?? ""),
    name: String(claims.name ?? ""),
    phone: String(claims.phone_number ?? ""),
    ...(business ? { business } : {}),
  };
}
