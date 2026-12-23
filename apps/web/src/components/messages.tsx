import { NextIntlClientProvider } from "next-intl";
import { getMessages } from "next-intl/server";
import type { ReactNode } from "react";

export async function Messages({ only, children }: { only: string[]; children: ReactNode }) {
  const messages = await getMessages();
  const picked = Object.fromEntries(
    only.filter((key) => key in messages).map((key) => [key, messages[key]]),
  );
  return <NextIntlClientProvider messages={picked}>{children}</NextIntlClientProvider>;
}
