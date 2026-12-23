import "server-only";

/**
 * Core's copilot address on the Resana Hire Stack, or null when the product runs on its own.
 * Read at request time, never baked into the build; anything that is not http(s) is ignored.
 */
export function copilotUrl(): string | null {
  const base = process.env.RESANA_COPILOT_URL;
  return base && /^https?:\/\//.test(base) ? base : null;
}
