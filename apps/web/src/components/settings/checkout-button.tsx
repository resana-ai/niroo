"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { CreditCard } from "lucide-react";
import { useTranslations } from "next-intl";
import { useTransition } from "react";
import { checkout } from "@/lib/actions/owner";

export function CheckoutButton({
  product,
  hireId,
}: {
  product: "project" | "extension" | "plus";
  hireId?: string;
}) {
  const t = useTranslations("settings.billing");
  const toast = useToast();
  const [pending, run] = useTransition();
  return (
    <Button
      variant={product === "plus" ? "primary" : "solid"}
      loading={pending}
      disabled={product === "extension" && !hireId}
      onClick={() =>
        run(async () => {
          const result = await checkout(product, hireId);
          if (result.ok) window.location.assign(result.data.url);
          else
            toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
              tone: "danger",
            });
        })
      }
    >
      <CreditCard className="size-4" aria-hidden />
      {product === "extension" ? t("extend") : t("pay")}
    </Button>
  );
}
