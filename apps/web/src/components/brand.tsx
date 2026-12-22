import { NirooMark } from "@resana/ui/product-icon";
import { useTranslations } from "next-intl";

export function Wordmark({ size = 28 }: { size?: number }) {
  const t = useTranslations("meta");
  return (
    <span className="inline-flex items-center gap-2.5">
      <NirooMark size={size} title={t("brand")} />
      <span className="text-lg font-bold tracking-tight">{t("brand")}</span>
    </span>
  );
}
