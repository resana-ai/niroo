"use client";

import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { Briefcase, ExternalLink, FileText, GraduationCap, Languages } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useTransition } from "react";
import { Editable } from "@/components/read-only";
import { cvLink } from "@/lib/actions/owner";
import { formatNumber, type Locale } from "@/lib/format";

export function CvCard({
  candidateId,
  cv,
}: {
  candidateId: string;
  cv: { file_id: string; name: string | null; parsed: Record<string, unknown> };
}) {
  const t = useTranslations("candidate.cv");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [pending, start] = useTransition();
  const parsed = cv.parsed;
  const role = typeof parsed.last_role === "string" ? parsed.last_role : null;
  const years = typeof parsed.years_experience === "number" ? parsed.years_experience : null;
  const skills = Array.isArray(parsed.skills) ? (parsed.skills as string[]) : [];
  const languages = Array.isArray(parsed.languages) ? (parsed.languages as string[]) : [];
  const education = typeof parsed.education === "string" ? parsed.education : null;
  const summary = typeof parsed.summary === "string" ? parsed.summary : "";

  function open() {
    start(async () => {
      const result = await cvLink(candidateId, cv.file_id);
      if (result.ok) window.open(result.data.url, "_blank", "noopener");
      else
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
    });
  }

  return (
    <section className="rounded-card border border-line bg-surface p-5 shadow-soft">
      <p className="flex items-center gap-2 font-bold">
        <FileText className="size-5 text-violet-700 dark:text-violet" aria-hidden />
        {t("title")}
        {parsed.source === "ai" ? <Badge tone="violet">{t("readByAi")}</Badge> : null}
      </p>
      <dl className="mt-4 flex flex-col gap-3 text-sm">
        {role || years !== null ? (
          <div className="flex gap-2.5">
            <Briefcase className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
            <div>
              <dt className="sr-only">{t("experience")}</dt>
              <dd className="font-medium">
                {role ?? t("noRole")}
                {years !== null ? (
                  <span className="text-muted">
                    {" "}
                    · {t("years", { count: formatNumber(years, locale, 1) })}
                  </span>
                ) : null}
              </dd>
            </div>
          </div>
        ) : null}
        {education ? (
          <div className="flex gap-2.5">
            <GraduationCap className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
            <div>
              <dt className="sr-only">{t("education")}</dt>
              <dd>{education}</dd>
            </div>
          </div>
        ) : null}
        {languages.length ? (
          <div className="flex gap-2.5">
            <Languages className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden />
            <div>
              <dt className="sr-only">{t("languages")}</dt>
              <dd>{languages.join(", ")}</dd>
            </div>
          </div>
        ) : null}
        {skills.length ? (
          <div>
            <dt className="mb-1.5 text-muted">{t("skills")}</dt>
            <dd className="flex flex-wrap gap-1.5">
              {skills.map((skill) => (
                <Badge key={skill} tone="sky">
                  {skill}
                </Badge>
              ))}
            </dd>
          </div>
        ) : null}
        {summary ? <p className="leading-7 text-muted">{summary}</p> : null}
      </dl>
      <Editable>
        <Button
          variant="outline"
          size="sm"
          className="mt-4 w-full"
          loading={pending}
          onClick={open}
        >
          <ExternalLink className="size-4" aria-hidden />
          {cv.name ? t("openNamed", { name: cv.name }) : t("open")}
        </Button>
        <p className="mt-2 text-xs leading-6 text-muted">{t("privacy")}</p>
      </Editable>
    </section>
  );
}
