import type { Problem } from "../api/errors";
import { ApiError } from "../api/errors";

export type Result<T = undefined> = { ok: true; data: T } | { ok: false; problem: Problem };

export async function attempt<T>(work: () => Promise<T>): Promise<Result<T>> {
  try {
    return { ok: true, data: await work() };
  } catch (error) {
    if (error instanceof ApiError) return { ok: false, problem: error.problem };
    throw error;
  }
}
