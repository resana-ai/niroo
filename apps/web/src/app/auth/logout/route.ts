import { type NextRequest, NextResponse } from "next/server";
import { env } from "@/lib/env";
import { revoke, signOutPage } from "@/lib/identity";
import { readSession, SESSION_COOKIE } from "@/lib/session";

export async function POST(request: NextRequest) {
  const session = await readSession(request.cookies.get(SESSION_COOKIE)?.value, env.sessionSecret);
  if (session) await revoke(session.refreshToken);
  // Core's session ends too, or the next person at this computer is signed in without a code
  const target = (await signOutPage()) ?? new URL("/", env.publicUrl);
  const response = NextResponse.redirect(target, { status: 303 });
  response.cookies.delete(SESSION_COOKIE);
  return response;
}
