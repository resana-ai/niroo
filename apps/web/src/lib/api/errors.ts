export interface Problem {
  type?: string;
  title?: string;
  status?: number;
  detail?: string | null;
  code?: string;
  retry_after?: number;
  [key: string]: unknown;
}

export class ApiError extends Error {
  constructor(readonly problem: Problem) {
    super(problem.detail ?? problem.title ?? "request failed");
  }

  get code(): string {
    return this.problem.code ?? "NIROO_INTERNAL_ERROR";
  }

  get status(): number {
    return this.problem.status ?? 500;
  }
}

export function toProblem(error: unknown): Problem {
  if (error instanceof ApiError) return error.problem;
  if (error && typeof error === "object") return error as Problem;
  return { title: String(error) };
}

export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || result.data === undefined) {
    const problem = (result.error ?? { status: result.response.status }) as Problem;
    throw new ApiError({ status: result.response.status, ...problem });
  }
  return result.data;
}
