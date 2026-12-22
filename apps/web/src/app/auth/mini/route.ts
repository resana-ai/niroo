import { type NextRequest, NextResponse } from "next/server";
import { env } from "@/lib/env";
import { IdentityError, miniAppTokens } from "@/lib/identity";
import { MINI_LINK, miniTarget } from "@/lib/mini";
import { ownerSession, sessionCookie } from "@/lib/owner-session";
import { MINI_COOKIE, SESSION_COOKIE, sealMini, sealSession } from "@/lib/session";

export async function POST(request: NextRequest) {
  if (request.headers.get("origin") !== new URL(env.publicUrl).origin) {
    return NextResponse.json({ error: "forbidden" }, { status: 403 });
  }
  const body = (await request.json().catch(() => null)) as {
    init_data?: unknown;
    to?: unknown;
  } | null;
  const initData = typeof body?.init_data === "string" ? body.init_data : "";
  const to = miniTarget(typeof body?.to === "string" ? body.to : null);
  if (initData.length < 10 || initData.length > 8192) {
    return NextResponse.json({ error: "invalid_request" }, { status: 400 });
  }
  try {
    const owner = await ownerSession(await miniAppTokens(initData));
    const response = NextResponse.json({ redirect: owner.business ? to : "/start" });
    response.cookies.set(
      SESSION_COOKIE,
      await sealSession(owner.session, env.sessionSecret),
      sessionCookie(),
    );
    return response;
  } catch (error) {
    if (error instanceof IdentityError && error.code === "account_not_linked") {
      const response = NextResponse.json({
        redirect: `/auth/login?next=${encodeURIComponent(MINI_LINK)}`,
        linking: true,
      });
      response.cookies.set(MINI_COOKIE, await sealMini({ initData, to }, env.sessionSecret), {
        httpOnly: true,
        sameSite: "lax",
        secure: env.secureCookies,
        path: "/auth",
        maxAge: 600,
      });
      return response;
    }
    return NextResponse.json({ error: "invalid_launch" }, { status: 401 });
  }
}
