import "server-only";
import { cookies, headers } from "next/headers";
import { env } from "./env";
import { readSession, SESSION_COOKIE, SESSION_HEADER, type Session } from "./session";

export async function getSession(): Promise<Session | null> {
  const forwarded = (await headers()).get(SESSION_HEADER) ?? undefined;
  const stored = (await cookies()).get(SESSION_COOKIE)?.value;
  return readSession(forwarded ?? stored, env.sessionSecret);
}
