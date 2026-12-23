"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { useTranslations } from "next-intl";
import { useTransition } from "react";
import { useRouter } from "@/i18n/navigation";
import { acceptInvite } from "@/lib/actions/session";

export function InviteAccept({
  token,
  business,
  home,
}: {
  token: string;
  business: string;
  home: string;
}) {
  const t = useTranslations("invite");
  const toast = useToast();
  const router = useRouter();
  const [pending, start] = useTransition();

  function accept() {
    start(async () => {
      const result = await acceptInvite(token);
      if (result.ok) {
        toast.show(t("joined", { business }), { tone: "success" });
        router.replace(home);
      } else {
        toast.show(result.problem.detail ?? t("failed"), { tone: "danger" });
      }
    });
  }

  return (
    <Button variant="primary" loading={pending} onClick={accept}>
      {t("accept", { business })}
    </Button>
  );
}
