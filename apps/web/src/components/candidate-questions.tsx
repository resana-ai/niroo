"use client";

import { Button } from "@resana/ui/button";
import { SectionTitle } from "@resana/ui/section-title";
import { useToast } from "@resana/ui/toast";
import { MessageCircle } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { Editable } from "@/components/read-only";
import { answerCandidateQuestion } from "@/lib/actions/owner";

interface Question {
  id: string;
  display_name: string;
  text: string;
  status: string;
  answer?: string | null;
  asked_count: number;
}

export function CandidateQuestions({
  hireId,
  questions,
}: {
  hireId: string;
  questions: Question[];
}) {
  const t = useTranslations("hire.questions");
  const toast = useToast();
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [pending, start] = useTransition();
  const open = questions.filter((q) => q.status === "open");
  if (!open.length) return null;
  return (
    <section className="animate-rise">
      <SectionTitle className="mb-1 text-lg font-bold">{t("title")}</SectionTitle>
      <p className="mb-3 text-sm text-muted">{t("body")}</p>
      <ul className="flex flex-col gap-3">
        {open.map((question) => (
          <li key={question.id} className="rounded-card border border-copper/40 bg-surface p-4">
            <p className="flex items-start gap-2 font-semibold">
              <MessageCircle className="mt-1 size-4 shrink-0 text-copper-700" aria-hidden />
              {question.text}
            </p>
            <p className="mt-1 text-xs text-muted">
              {t("askedBy", { name: question.display_name, count: question.asked_count })}
            </p>
            <Editable>
              <form
                className="mt-3 flex gap-2"
                onSubmit={(event) => {
                  event.preventDefault();
                  const answer = drafts[question.id]?.trim();
                  if (!answer) return;
                  start(async () => {
                    const result = await answerCandidateQuestion(question.id, answer, hireId);
                    toast.show(result.ok ? t("sent") : (result.problem.detail ?? t("failed")), {
                      tone: result.ok ? "success" : "danger",
                    });
                  });
                }}
              >
                <input
                  value={drafts[question.id] ?? ""}
                  onChange={(event) => setDrafts({ ...drafts, [question.id]: event.target.value })}
                  placeholder={t("placeholder")}
                  aria-label={t("placeholder")}
                  className="h-11 min-w-0 flex-1 rounded-control border border-line bg-bg px-3"
                />
                <Button type="submit" variant="solid" loading={pending}>
                  {t("answer")}
                </Button>
              </form>
            </Editable>
          </li>
        ))}
      </ul>
    </section>
  );
}
