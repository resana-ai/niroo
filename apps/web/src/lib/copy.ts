import "server-only";
import { getMessages } from "next-intl/server";
import type en from "@/i18n/messages/en.json";

export type Copy = typeof en;

export async function copy(): Promise<Copy> {
  return (await getMessages()) as unknown as Copy;
}
