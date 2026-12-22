import { type NextRequest, NextResponse } from "next/server";
import { env } from "@/lib/env";
import { readSession, SESSION_COOKIE } from "@/lib/session";

const ID = "[A-Za-z0-9_-]+";
const ALLOWED: Record<string, RegExp[]> = {
  GET: [
    new RegExp(`^/v1/hires/${ID}/poster$`),
    new RegExp(`^/v1/interviews/${ID}/ics$`),
    new RegExp(`^/v1/candidates/${ID}/files/${ID}(?:\\.[a-z]+)?$`),
    new RegExp(`^/v1/candidates/${ID}/transcript$`),
    new RegExp(`^/v1/exports/${ID}$`),
  ],
  POST: [
    /^\/v1\/chat\/ticket$/,
    /^\/v1\/chat\/messages$/,
    /^\/v1\/ai\/assist$/,
    /^\/v1\/ai\/classify$/,
  ],
};
const PASS_HEADERS = ["content-type", "content-disposition", "cache-control"];

async function forward(request: NextRequest, path: string[]): Promise<Response> {
  const target = `/${path.join("/")}`;
  if (!(ALLOWED[request.method] ?? []).some((pattern) => pattern.test(target))) {
    return NextResponse.json({ title: "not found", status: 404 }, { status: 404 });
  }
  const session = await readSession(request.cookies.get(SESSION_COOKIE)?.value, env.sessionSecret);
  if (!session)
    return NextResponse.json({ title: "unauthenticated", status: 401 }, { status: 401 });
  const headers: Record<string, string> = {
    Authorization: `Bearer ${session.accessToken}`,
    "Accept-Language": "en",
  };
  if (session.business) headers["X-Resana-Org"] = session.business;
  if (request.method === "POST") headers["Content-Type"] = "application/json";
  const upstream = await fetch(`${env.apiUrl}${target}${request.nextUrl.search}`, {
    method: request.method,
    headers,
    body: request.method === "POST" ? await request.text() : undefined,
    cache: "no-store",
  });
  const out = new Headers();
  for (const name of PASS_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers: out });
}

export async function GET(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  return forward(request, (await context.params).path);
}

export async function POST(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  return forward(request, (await context.params).path);
}
