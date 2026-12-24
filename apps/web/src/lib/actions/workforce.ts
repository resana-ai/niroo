"use server";
import { revalidatePath } from "next/cache";
import { api } from "../api/client";
import { unwrap } from "../api/errors";
import type { Proposal } from "../workforce";
import { attempt } from "./result";

export async function requestBudget(hireId: string, version: number, body: Proposal) {
  return attempt(async () => {
    const result = unwrap(
      await (
        await api()
      ).POST("/v1/hires/{hire_id}/budgets", {
        params: { path: { hire_id: hireId } },
        headers: { "If-Match": `"${version}"` },
        body,
      }),
    );
    revalidatePath("/[locale]", "layout");
    return result.id;
  });
}

export async function decideBudget(planId: string, decision: "approve" | "reject", note: string) {
  return attempt(async () => {
    const result = unwrap(
      await (
        await api()
      ).POST("/v1/workforce/{plan_id}/decision", {
        params: { path: { plan_id: planId } },
        body: { decision, note },
      }),
    );
    revalidatePath("/[locale]", "layout");
    return result.status;
  });
}
