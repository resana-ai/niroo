"use server";

import { revalidatePath } from "next/cache";
import { publicApi } from "../api/client";
import { unwrap } from "../api/errors";
import type { components } from "../api/schema";
import { attempt, type Result } from "./result";

type S = components["schemas"];
type Interview = Record<string, unknown> | null;
type Reason = S["ReportIn"]["reason"];

const TOKEN = /^[A-Za-z0-9_-]{8,200}$/;
const CODE = /^[A-Za-z0-9_-]{3,40}$/;

function checked(value: string, pattern: RegExp): string {
  if (!pattern.test(value)) throw new Error("invalid reference");
  return value;
}

function token(value: string) {
  return { params: { path: { token: checked(value, TOKEN) } } };
}

export async function captcha(): Promise<Result<{ challenge: string; difficulty: number }>> {
  return attempt(async () => unwrap(await (await publicApi()).GET("/v1/public/captcha")));
}

export async function apply(
  code: string,
  name: string,
  phone: string | null,
  proof: { challenge: string; nonce: string },
): Promise<Result<{ token: string; resumed: boolean }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/apply/{code}", {
        params: { path: { code: checked(code, CODE) } },
        body: { name, phone: phone || null, captcha: proof },
      }),
    );
    return { token: out.candidate_token, resumed: out.resumed };
  });
}

export async function chatTicket(value: string): Promise<Result<S["ChatTicketOut"]>> {
  return attempt(async () =>
    unwrap(
      await (await publicApi()).POST("/v1/public/candidates/{token}/chat-ticket", token(value)),
    ),
  );
}

export async function say(value: string, text: string, action?: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/candidates/{token}/messages", {
        ...token(value),
        body: { text, action: action ?? null },
      }),
    );
    return undefined;
  });
}

export async function upload(value: string, form: FormData): Promise<Result> {
  return attempt(async () => {
    const file = form.get("file");
    if (!(file instanceof File) || file.size === 0) throw new Error("no file");
    unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/candidates/{token}/uploads", {
        ...token(value),
        body: { file: file as unknown as string },
        bodySerializer: () => {
          const data = new FormData();
          data.append("file", file, file.name);
          return data;
        },
      }),
    );
    revalidatePath(`/c/${value}`);
    return undefined;
  });
}

async function interviewCall(
  value: string,
  verb: "confirm" | "reschedule" | "cancel",
): Promise<Interview> {
  const client = await publicApi();
  const params = token(value);
  const result =
    verb === "confirm"
      ? await client.POST("/v1/public/candidates/{token}/interview/confirm", params)
      : verb === "reschedule"
        ? await client.POST("/v1/public/candidates/{token}/interview/reschedule", params)
        : await client.POST("/v1/public/candidates/{token}/interview/cancel", params);
  return (unwrap(result) ?? null) as Interview;
}

export async function interview(
  value: string,
  verb: "confirm" | "reschedule" | "cancel",
): Promise<Result<Interview>> {
  return attempt(async () => {
    const out = await interviewCall(value, verb);
    revalidatePath(`/c/${value}`);
    return out;
  });
}

export async function pick(value: string, index: number): Promise<Result<Interview>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/candidates/{token}/interview/pick", {
        ...token(value),
        body: { slot_index: index },
      }),
    );
    revalidatePath(`/c/${value}`);
    return (out ?? null) as Interview;
  });
}

export async function leave(value: string, verb: "withdraw" | "unsubscribe"): Promise<Result> {
  return attempt(async () => {
    const client = await publicApi();
    unwrap(
      verb === "withdraw"
        ? await client.POST("/v1/public/candidates/{token}/withdraw", token(value))
        : await client.POST("/v1/public/candidates/{token}/unsubscribe", token(value)),
    );
    revalidatePath(`/c/${value}`);
    return undefined;
  });
}

export async function answerPool(value: string, join: boolean): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/candidates/{token}/pool", { ...token(value), body: { join } }),
    );
    revalidatePath(`/c/${value}`);
    return undefined;
  });
}

export async function askHuman(value: string, text: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/candidates/{token}/human-review", { ...token(value), body: { text } }),
    );
    return undefined;
  });
}

export async function dataRequest(
  value: string,
  kind: "erase" | "export",
): Promise<Result<{ otpId: string; masked: string }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/candidates/{token}/data-request", { ...token(value), body: { kind } }),
    );
    return { otpId: out.otp_id, masked: out.masked_phone };
  });
}

export async function dataVerify(
  value: string,
  kind: "erase" | "export",
  otpId: string,
  code: string,
): Promise<Result<Record<string, unknown>>> {
  return attempt(async () =>
    unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/candidates/{token}/data-request/verify", {
        ...token(value),
        body: { kind, otp_id: otpId, code },
      }),
    ),
  );
}

export async function report(
  code: string,
  reason: Reason,
  details: string,
  proof: { challenge: string; nonce: string },
): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await publicApi()
      ).POST("/v1/public/reports", {
        body: { code: checked(code, CODE), reason, details: details || null, captcha: proof },
      }),
    );
    return undefined;
  });
}
