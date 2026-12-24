"use server";

import { revalidatePath } from "next/cache";
import { api } from "../api/client";
import { unwrap } from "../api/errors";
import type { components } from "../api/schema";
import { attempt, type Result } from "./result";

type S = components["schemas"];
type Power = "project" | "publish" | "message" | "decide";

function refresh(section: string) {
  revalidatePath(`/settings/${section}`, "page");
  revalidatePath("/", "layout");
}

export async function updateBusiness(
  patch: S["BusinessPatch"],
  version: number,
): Promise<Result<S["BusinessOut"]>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).PATCH("/v1/business", { params: { header: { "if-match": `"${version}"` } }, body: patch }),
    );
    refresh("business");
    return out;
  });
}

export async function saveAutonomy(body: S["AutonomyIO"]): Promise<Result<S["AutonomyIO"]>> {
  return attempt(async () => {
    const out = unwrap(await (await api()).PUT("/v1/settings/autonomy", { body }));
    refresh("autonomy");
    return out;
  });
}

export async function readAvailability(
  text: string,
  expectedVersion: number,
): Promise<Result<S["AvailabilityOut"]>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).PUT("/v1/settings/availability", {
        body: { text, expected_version: expectedVersion, confirm: false },
      }),
    );
    return out;
  });
}

export async function saveAvailability(body: {
  expected_version: number;
  exceptions: string[];
  weekly_slots: S["WeeklySlotIO"][];
  session_minutes: number;
  gap_minutes: number;
}): Promise<Result<S["AvailabilityOut"]>> {
  return attempt(async () => {
    const out = unwrap(
      await (await api()).PUT("/v1/settings/availability", { body: { ...body, confirm: true } }),
    );
    refresh("availability");
    return out;
  });
}

export async function saveTemplates(body: S["TemplatesIO"]): Promise<Result<S["TemplatesIO"]>> {
  return attempt(async () => {
    const out = unwrap(await (await api()).PUT("/v1/settings/templates", { body }));
    refresh("templates");
    return out;
  });
}

export async function connectChannel(
  platform: "bale" | "telegram",
  handle: string,
  title: string,
): Promise<Result<S["ChannelOut"]>> {
  return attempt(async () => {
    const out = unwrap(
      await (await api()).POST("/v1/channels", { body: { platform, handle, title } }),
    );
    refresh("channels");
    return out;
  });
}

export async function disconnectChannel(id: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).DELETE("/v1/channels/{channel_id}", { params: { path: { channel_id: id } } }),
    );
    refresh("channels");
    return undefined;
  });
}

export async function saveNotifications(
  patch: S["NotificationsPatch"],
): Promise<Result<S["NotificationsIO"]>> {
  return attempt(async () => {
    const out = unwrap(await (await api()).PATCH("/v1/settings/notifications", { body: patch }));
    refresh("notifications");
    return out;
  });
}

export async function inviteMember(
  name: string,
  role: "delegate" | "viewer",
  powers: Power[],
): Promise<Result<{ url: string; expiresAt: string }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/business/members", { body: { display_name: name, role, powers } }),
    );
    refresh("members");
    return { url: out.invite_url, expiresAt: out.expires_at };
  });
}

export async function updateMember(id: string, powers: Power[]): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).PATCH("/v1/business/members/{member_id}", {
        params: { path: { member_id: id } },
        body: { powers },
      }),
    );
    refresh("members");
    return undefined;
  });
}

export async function removeMember(id: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).DELETE("/v1/business/members/{member_id}", { params: { path: { member_id: id } } }),
    );
    refresh("members");
    return undefined;
  });
}

export async function forgetMemory(id: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (await api()).DELETE("/v1/memory/{item_id}", { params: { path: { item_id: id } } }),
    );
    refresh("memory");
    return undefined;
  });
}

export async function createWebhook(
  url: string,
  events: S["WebhookCreate"]["events"],
  description: string,
): Promise<Result<{ secret: string }>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/webhooks", { body: { url, events, description: description || null } }),
    );
    refresh("webhooks");
    return { secret: out.secret };
  });
}

export async function deleteWebhook(id: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (
        await api()
      ).DELETE("/v1/webhooks/{webhook_id}", { params: { path: { webhook_id: id } } }),
    );
    refresh("webhooks");
    return undefined;
  });
}

export async function removePoolMember(id: string): Promise<Result> {
  return attempt(async () => {
    unwrap(
      await (await api()).DELETE("/v1/pool/{entry_id}", { params: { path: { entry_id: id } } }),
    );
    refresh("pool");
    return undefined;
  });
}

export async function testWebhook(id: string): Promise<Result<S["WebhookTestOut"]>> {
  return attempt(async () => {
    const out = unwrap(
      await (
        await api()
      ).POST("/v1/webhooks/{webhook_id}/test", { params: { path: { webhook_id: id } } }),
    );
    refresh("webhooks");
    return out;
  });
}
