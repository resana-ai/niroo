import { type NextRequest, NextResponse } from "next/server";
import { env } from "@/lib/env";
import { linkMessenger } from "@/lib/identity";
import { MINI_HOME, miniTarget } from "@/lib/mini";
import { MINI_COOKIE, readMini, readSession, SESSION_COOKIE } from "@/lib/session";

export async function GET(request: NextRequest) {
  const session = await readSession(request.cookies.get(SESSION_COOKIE)?.value, env.sessionSecret);
  if (!session) {
    return NextResponse.redirect(new URL("/auth/login", env.publicUrl));
  }
  const launch = await readMini(request.cookies.get(MINI_COOKIE)?.value, env.sessionSecret);
  if (launch) await linkMessenger(session.accessToken, launch.initData);
  const target = !session.business ? "/start" : launch ? miniTarget(launch.to) : MINI_HOME;
  const response = NextResponse.redirect(new URL(target, env.publicUrl));
  response.cookies.delete({ name: MINI_COOKIE, path: "/auth" });
  return response;
}
