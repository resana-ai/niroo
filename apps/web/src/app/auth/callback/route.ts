import { type NextRequest, NextResponse } from "next/server";
import { env } from "@/lib/env";
import { exchangeCode, signInFailed } from "@/lib/identity";
import { MINI_LINK } from "@/lib/mini";
import { ownerSession, sessionCookie } from "@/lib/owner-session";
import { safeReturnTo } from "@/lib/return-to";
import { FLOW_COOKIE, readFlow, SESSION_COOKIE, sealSession } from "@/lib/session";

const INVITE = /^\/invite\/[A-Za-z0-9_-]{10,200}$/;

export async function GET(request: NextRequest) {
  const flow = await readFlow(request.cookies.get(FLOW_COOKIE)?.value, env.sessionSecret);
  const code = request.nextUrl.searchParams.get("code");
  const state = request.nextUrl.searchParams.get("state");
  if (!flow || !code || state !== flow.state) {
    return NextResponse.redirect(signInFailed(flow?.next ?? "/", flow?.locale));
  }
  let owner;
  try {
    owner = await ownerSession(await exchangeCode(code, flow.verifier));
  } catch {
    // not straight back to the sign-in: with Core half up that would go round and round
    return NextResponse.redirect(signInFailed(flow.next, flow.locale));
  }
  const route = new URL(safeReturnTo(flow.next), env.publicUrl).pathname.replace(
    /^\/(fa|en)(?=\/|$)/,
    "",
  );
  const keep = flow.next === MINI_LINK || INVITE.test(route);
  const target =
    owner.business || keep
      ? safeReturnTo(flow.next)
      : flow.locale === "fa"
        ? "/fa/start"
        : "/start";
  const response = NextResponse.redirect(new URL(target, env.publicUrl));
  response.cookies.set(
    SESSION_COOKIE,
    await sealSession(owner.session, env.sessionSecret),
    sessionCookie(),
  );
  response.cookies.delete({ name: FLOW_COOKIE, path: "/auth" });
  return response;
}
