const encoder = new TextEncoder();

export function leadingZeroBits(bytes: Uint8Array): number {
  let bits = 0;
  for (const byte of bytes) {
    if (byte === 0) {
      bits += 8;
      continue;
    }
    return bits + Math.clz32(byte) - 24;
  }
  return bits;
}

export async function solve(
  challenge: string,
  difficulty: number,
  options: { batch?: number; signal?: AbortSignal; onProgress?: (tries: number) => void } = {},
): Promise<string> {
  const batch = options.batch ?? 256;
  for (let start = 0; ; start += batch) {
    if (options.signal?.aborted) throw new DOMException("aborted", "AbortError");
    const attempts = Array.from({ length: batch }, (_, offset) => {
      const nonce = (start + offset).toString(36);
      return crypto.subtle
        .digest("SHA-256", encoder.encode(`${challenge}:${nonce}`))
        .then((digest) => (leadingZeroBits(new Uint8Array(digest)) >= difficulty ? nonce : null));
    });
    const found = (await Promise.all(attempts)).find((nonce) => nonce !== null);
    if (found) return found;
    options.onProgress?.(start + batch);
  }
}
