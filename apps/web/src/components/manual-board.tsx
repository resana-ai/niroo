"use client";

import { Button } from "@resana/ui/button";
import { CheckCheck, ClipboardList, ExternalLink } from "lucide-react";
import { useState, useTransition } from "react";
import { CopyButton } from "@/components/copy-button";
import { Editable } from "@/components/read-only";
import { recordBoardPost } from "@/lib/actions/owner";
import type { Publication } from "@/lib/api/types";

function webLink(value: string | null) {
  if (!value || !URL.canParse(value)) return null;
  const url = new URL(value);
  return /^https?:$/.test(url.protocol) && !url.username && !url.password ? url.href : null;
}

export function ManualBoard({
  publication,
  hireId,
  fa,
  active,
}: {
  publication: Publication;
  hireId: string;
  fa: boolean;
  active: boolean;
}) {
  const [pending, start] = useTransition();
  const [problem, setProblem] = useState("");
  const [saved, setSaved] = useState<string | null>(null);
  const external = webLink(saved ?? publication.url);
  if (publication.status === "published" || saved !== null) {
    return (
      <div role="status" className="flex w-full flex-wrap items-center gap-2 text-sm">
        <CheckCheck className="size-4" aria-hidden />
        {fa ? "انتشار آگهی ثبت شد." : "Posting recorded."}
        {external ? (
          <a
            href={external}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 font-semibold underline"
          >
            {fa ? "مشاهده آگهی" : "View listing"}
            <ExternalLink className="size-4" aria-hidden />
          </a>
        ) : null}
      </div>
    );
  }
  if (!active || publication.status !== "awaiting_manual" || !publication.guide) return null;
  const fields = [
    [fa ? "عنوان آگهی" : "Title", publication.guide.title],
    [fa ? "متن آگهی" : "Ad text", publication.guide.body],
    [fa ? "پیوند درخواست" : "Application link", publication.guide.link],
  ] as const;
  return (
    <Editable>
      <details className="w-full min-w-0 rounded-control border border-line p-3 text-sm">
        <summary className="cursor-pointer font-semibold">
          <ClipboardList className="me-1 inline size-4" aria-hidden />
          {fa ? "آماده‌سازی و ثبت انتشار" : "Prepare and record your post"}
        </summary>
        <p className="my-3 text-muted">
          {fa
            ? "آگهی و پیوند درخواست را در حساب خود منتشر کنید. سپس انتشار را اینجا ثبت کنید."
            : "Post the ad and application link from your board account, then record it here."}
        </p>
        {fields.map(([label, value]) =>
          typeof value === "string" && value ? (
            <div key={label} className="border-t border-line py-2">
              <div className="flex items-center justify-between gap-2">
                <strong>{label}</strong>
                <CopyButton value={value} />
              </div>
              <p dir="auto" className="whitespace-pre-wrap [overflow-wrap:anywhere]">
                {value}
              </p>
            </div>
          ) : null,
        )}
        <form
          className="flex flex-col gap-2 pt-2"
          onSubmit={(event) => {
            event.preventDefault();
            const url = String(new FormData(event.currentTarget).get("url") ?? "").trim();
            if (url && !webLink(url)) {
              setProblem(fa ? "پیوند عمومی آگهی را وارد کنید." : "Enter a public web address.");
              return;
            }
            setProblem("");
            start(async () => {
              const result = await recordBoardPost(publication.id, hireId, url);
              if (result.ok) setSaved(url);
              else
                setProblem(
                  result.problem.detail ?? (fa ? "ثبت انجام نشد." : "Could not record the post."),
                );
            });
          }}
        >
          <label className="grid gap-1">
            {fa ? "پیوند آگهی منتشرشده (اختیاری)" : "Published listing URL (optional)"}
            <input
              name="url"
              type="url"
              dir="ltr"
              maxLength={400}
              placeholder="https://"
              className="w-full rounded-control border border-line bg-surface px-3 py-2"
            />
          </label>
          {problem ? <p role="alert">{problem}</p> : null}
          <Button type="submit" size="sm" loading={pending} disabled={pending}>
            {fa ? "آگهی را منتشر کردم" : "I posted the ad"}
          </Button>
        </form>
      </details>
    </Editable>
  );
}
