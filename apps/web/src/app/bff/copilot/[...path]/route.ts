import type { NextRequest } from "next/server";
import { env } from "@/lib/env";
import { readSession, SESSION_COOKIE } from "@/lib/session";

const ROUTES: {
  method: "GET" | "POST";
  pattern: RegExp;
  target: (match: RegExpMatchArray) => string;
  timeout: number;
}[] = [
  { method: "POST", pattern: /^runs$/, target: () => "/platform/v1/copilot/runs", timeout: 20_000 },
  {
    method: "GET",
    pattern: /^runs\/([A-Za-z0-9_-]{1,64})$/,
    target: (match) => `/platform/v1/copilot/runs/${match[1]}`,
    timeout: 15_000,
  },
  {
    method: "POST",
    pattern: /^runs\/([A-Za-z0-9_-]{1,64})\/decisions$/,
    target: (match) => `/platform/v1/copilot/runs/${match[1]}/decisions`,
    timeout: 20_000,
  },
  { method: "POST", pattern: /^assist$/, target: () => "/platform/v1/ai/assist", timeout: 70_000 },
  { method: "POST", pattern: /^refine$/, target: () => "/platform/v1/ai/refine", timeout: 70_000 },
  {
    method: "POST",
    pattern: /^classify$/,
    target: () => "/platform/v1/ai/classify",
    timeout: 70_000,
  },
];
const LIMIT = 40_000;

function sameOrigin(request: NextRequest): boolean {
  const origin = request.headers.get("origin");
  if (!origin) return request.headers.get("sec-fetch-site") === "same-origin";
  return origin === new URL(env.publicUrl).origin;
}

function problem(status: number, title: string): Response {
  return new Response(JSON.stringify({ type: "about:blank", title, status }), {
    status,
    headers: { "Content-Type": "application/problem+json", "Cache-Control": "no-store" },
  });
}

async function handle(request: NextRequest, { params }: { params: Promise<{ path: string[] }> }) {
  if (!env.hireCoreUrl) return problem(404, "Not found");
  const joined = (await params).path.join("/");
  let match: RegExpMatchArray | null = null;
  const route = ROUTES.find((candidate) => {
    if (candidate.method !== request.method) return false;
    match = joined.match(candidate.pattern);
    return match !== null;
  });
  if (!route || !match) return problem(404, "Not found");
  const session = await readSession(request.cookies.get(SESSION_COOKIE)?.value, env.sessionSecret);
  if (!session) return problem(401, "Sign in first");
  const headers: Record<string, string> = {
    Authorization: `Bearer ${session.accessToken}`,
    Accept: "application/json",
  };
  let body: string | undefined;
  if (request.method === "POST") {
    if (!sameOrigin(request)) return problem(403, "Cross-site request refused");
    if (!(request.headers.get("content-type") ?? "").startsWith("application/json"))
      return problem(415, "JSON only");
    body = await request.text();
    if (body.length > LIMIT) return problem(413, "Request too large");
    headers["Content-Type"] = "application/json";
  }
  if (session.business) headers["X-Resana-Org"] = session.business;
  try {
    const upstream = await fetch(`${env.identityUrl}${route.target(match)}`, {
      method: request.method,
      headers,
      ...(body === undefined ? {} : { body }),
      cache: "no-store",
      signal: AbortSignal.timeout(route.timeout),
    });
    return new Response(await upstream.text(), {
      status: upstream.status,
      headers: {
        "Content-Type": upstream.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return problem(504, "Resana Core did not answer in time");
  }
}

export { handle as GET, handle as POST };
