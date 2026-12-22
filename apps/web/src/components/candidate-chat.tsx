"use client";

import { useRouter } from "next/navigation";
import { useTranslations } from "next-intl";
import { useCallback } from "react";
import { ChatThread } from "@/components/chat-thread";
import { chatTicket, say, upload } from "@/lib/actions/candidate";

export function CandidateChat({ token }: { token: string }) {
  const t = useTranslations("me");
  const connect = useCallback(() => chatTicket(token), [token]);
  const send = useCallback((text: string, action?: string) => say(token, text, action), [token]);
  const attach = useCallback((form: FormData) => upload(token, form), [token]);
  const router = useRouter();
  const refresh = useCallback(() => router.refresh(), [router]);
  return (
    <div className="flex flex-col gap-2">
      <ChatThread
        key={token}
        connect={connect}
        send={send}
        upload={attach}
        startAction="start"
        placeholder={t("chatPlaceholder")}
        className="h-[32rem]"
        onUpdate={refresh}
      />
      <p className="text-xs leading-6 text-muted">{t("chatHint")}</p>
    </div>
  );
}
