import { buttonClass } from "@resana/ui/button";
import { Card, CardBody, CardHeader } from "@resana/ui/card";
import { ExternalLink } from "lucide-react";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { env } from "@/lib/env";

const DOES = ["post", "candidates", "close"] as const;

export default async function CompanionSettings({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!env.companion) notFound(); // only the previous Core has the browser companion
  setRequestLocale(locale);
  const t = await getTranslations("settings.companion");
  return (
    <Card>
      <CardHeader title={t("title")} description={t("body")} />
      <CardBody className="flex flex-col gap-4">
        {env.hireCoreUrl ? (
          <a
            href={`${env.hireCoreUrl}/account/companion`}
            target="_blank"
            rel="noopener noreferrer"
            className={buttonClass("primary", "md", "w-fit gap-2")}
          >
            {t("pair")}
            <ExternalLink className="size-4" aria-hidden />
          </a>
        ) : (
          <p className="text-sm text-muted">{t("standalone")}</p>
        )}
        <ul className="grid gap-3 sm:grid-cols-3">
          {DOES.map((key) => (
            <li key={key} className="rounded-control border border-line p-3 text-sm">
              <span className="block font-semibold">{t(`does.${key}.title`)}</span>
              <span className="block text-muted">{t(`does.${key}.body`)}</span>
            </li>
          ))}
        </ul>
        <p className="text-xs text-muted">{t("privacy")}</p>
        {env.hireCoreUrl ? (
          <p className="text-sm">
            {t("servicesBody")}{" "}
            <a
              href={`${env.hireCoreUrl}/integrations`}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-violet-700 underline-offset-2 hover:underline dark:text-sky"
            >
              {t("servicesManage")}
            </a>
          </p>
        ) : null}
      </CardBody>
    </Card>
  );
}
