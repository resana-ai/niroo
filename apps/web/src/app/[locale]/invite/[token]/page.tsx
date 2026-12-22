import { PageTitle } from "@resana/ui/page-art";
import { Badge } from "@resana/ui/badge";
import { buttonClass } from "@resana/ui/button";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import type { ReactNode } from "react";
import { InviteAccept } from "@/components/invite-accept";
import { PublicFrame } from "@/components/public-frame";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { ApiError, unwrap } from "@/lib/api/errors";

const TOKEN = /^[A-Za-z0-9_-]{10,200}$/;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("invite");
  return { title: t("title"), robots: { index: false, follow: false }, referrer: "no-referrer" };
}

function Card({ children }: { children: ReactNode }) {
  return (
    <div className="mx-auto mt-12 flex max-w-md flex-col gap-4 rounded-card border border-line bg-surface p-8 shadow-soft">
      {children}
    </div>
  );
}

export default async function InvitePage({
  params,
}: {
  params: Promise<{ locale: string; token: string }>;
}) {
  const { locale, token } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("invite");
  const powers = await getTranslations("settings.members.powers");
  let invitation;
  try {
    if (!TOKEN.test(token)) throw new ApiError({ status: 410 });
    invitation = unwrap(
      await (
        await api({ business: null })
      ).POST("/v1/business/members/invitation", { body: { token } }),
    );
  } catch (error) {
    if (error instanceof ApiError && (error.status === 410 || error.status === 422)) {
      return (
        <PublicFrame>
          <Card>
            <PageTitle className="text-xl font-bold" device="people">
              {t("expiredTitle")}
            </PageTitle>
            <p className="text-sm leading-7 text-muted">{t("expiredBody")}</p>
          </Card>
        </PublicFrame>
      );
    }
    throw error;
  }
  const business = invitation.business_name;
  if (invitation.already_member) {
    return (
      <PublicFrame>
        <Card>
          <PageTitle className="text-xl font-bold" device="people">
            {t("alreadyTitle", { business })}
          </PageTitle>
          <p className="text-sm leading-7 text-muted">{t("alreadyBody", { business })}</p>
          <Link href="/hires" className={buttonClass("primary", "md")}>
            {t("open")}
          </Link>
        </Card>
      </PublicFrame>
    );
  }
  const viewer = invitation.role === "viewer";
  return (
    <PublicFrame>
      <Card>
        <p className="text-sm text-muted">
          {business} · {invitation.city}
        </p>
        <PageTitle className="text-2xl font-bold" device="people">
          {t("heading", { business })}
        </PageTitle>
        <p className="leading-7">
          {t("invitedBy", {
            owner: invitation.owner_name || t("theOwner"),
            name: invitation.display_name,
          })}
        </p>
        <div className="flex flex-col gap-2 rounded-control bg-fg/4 p-4">
          <Badge tone={viewer ? "sky" : "copper"}>
            {viewer ? t("roleViewer") : t("roleDelegate")}
          </Badge>
          <p className="text-sm leading-7 text-muted">
            {viewer ? t("viewerBody") : t("delegateBody")}
          </p>
          {!viewer && invitation.powers.length ? (
            <ul aria-label={t("powers")} className="flex flex-col gap-1 text-sm">
              {invitation.powers.map((power) => (
                <li key={power}>{powers.has(`${power}.body`) ? powers(`${power}.body`) : power}</li>
              ))}
            </ul>
          ) : null}
        </div>
        <InviteAccept token={token} business={business} home={viewer ? "/hires" : "/approvals"} />
      </Card>
    </PublicFrame>
  );
}
