import { PageTitle } from "@resana/ui/page-art";
import { Progress } from "@resana/ui/progress";
import type { Metadata } from "next";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { CandidateStatus } from "@/components/badges";
import { CandidateChat } from "@/components/candidate-chat";
import { CandidateInterview } from "@/components/candidate-interview";
import { CandidatePool } from "@/components/candidate-pool";
import { CandidatePrivacy } from "@/components/candidate-privacy";
import { PublicFrame } from "@/components/public-frame";
import { publicApi } from "@/lib/api/client";
import { ApiError, unwrap } from "@/lib/api/errors";
import { env } from "@/lib/env";
import { formatNumber, type Locale } from "@/lib/format";

const TOKEN = /^[A-Za-z0-9_-]{8,200}$/;

export const metadata: Metadata = {
  robots: { index: false, follow: false },
  referrer: "no-referrer",
};

export default async function CandidatePage({
  params,
}: {
  params: Promise<{ locale: string; token: string }>;
}) {
  const { locale, token } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("me");
  const lang = (await getLocale()) as Locale;
  let status;
  try {
    if (!TOKEN.test(token)) throw new ApiError({ status: 410 });
    status = unwrap(
      await (
        await publicApi()
      ).GET("/v1/public/candidates/{token}", { params: { path: { token } } }),
    );
  } catch (error) {
    if (error instanceof ApiError && (error.status === 410 || error.status === 404)) {
      return (
        <PublicFrame>
          <div className="mx-auto mt-16 max-w-md rounded-card border border-line bg-surface p-8 text-center">
            <PageTitle className="text-xl font-bold" device="path" center>
              {t("expiredTitle")}
            </PageTitle>
            <p className="mt-2 text-sm leading-7 text-muted">{t("expiredBody")}</p>
          </div>
        </PublicFrame>
      );
    }
    throw error;
  }
  const answered = status.progress.answered ?? 0;
  const total = status.progress.total ?? 0;
  const closed = ["hired", "rejected", "withdrawn"].includes(status.status);

  return (
    <PublicFrame>
      <div className="flex flex-col gap-6 pt-4">
        <header className="animate-rise rounded-card border border-line bg-surface p-5 shadow-soft">
          <p className="text-sm text-muted">{status.business_name}</p>
          <PageTitle className="mt-1 text-2xl font-bold" device="path" center>
            {status.role_title}
          </PageTitle>
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <CandidateStatus status={status.status} />
            <span className="text-sm text-muted">{status.status_text}</span>
          </div>
          {total && !closed ? (
            <div className="mt-4 flex flex-col gap-1.5">
              <Progress value={answered} max={total} label={t("progress")} />
              <p className="text-xs text-muted">
                {t("answered", {
                  answered: formatNumber(Math.min(answered, total), lang),
                  total: formatNumber(total, lang),
                })}
              </p>
            </div>
          ) : null}
        </header>
        {status.interview ? (
          <CandidateInterview
            token={token}
            interview={status.interview as never}
            ics={`${env.apiPublicUrl}/v1/public/candidates/${token}/interview/ics`}
          />
        ) : null}
        {!closed ? <CandidateChat token={token} /> : null}
        {status.pool_offer || status.pool_until ? (
          <CandidatePool
            token={token}
            business={status.business_name}
            until={status.pool_until ?? null}
          />
        ) : null}
        <CandidatePrivacy
          token={token}
          canWithdraw={status.can_withdraw}
          unsubscribed={status.unsubscribed}
        />
      </div>
    </PublicFrame>
  );
}
