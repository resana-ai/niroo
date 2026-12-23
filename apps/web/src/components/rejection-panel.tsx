"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { useToast } from "@resana/ui/toast";
import { ArrowRight, HeartHandshake, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { confirmRejections } from "@/lib/actions/owner";
import { formatNumber, type Locale } from "@/lib/format";

interface Item {
  candidate_id: string;
  display_name: string;
  status: string;
  message: string;
}

export function RejectionPanel({ hireId, items }: { hireId: string; items: Item[] }) {
  const t = useTranslations("shortlist.rejections");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [selected, setSelected] = useState<Set<string>>(
    () => new Set(items.map((item) => item.candidate_id)),
  );
  const [open, setOpen] = useState(false);
  const [pending, start] = useTransition();
  if (!items.length) return null;
  const sample = items[0]?.message ?? "";

  function toggle(id: string) {
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function confirm() {
    start(async () => {
      const result = await confirmRejections(hireId, [...selected]);
      setOpen(false);
      toast.show(
        result.ok
          ? t("done", { count: formatNumber(result.data.rejected, locale) })
          : (result.problem.detail ?? t("failed")),
        { tone: result.ok ? "success" : "danger" },
      );
    });
  }

  return (
    <section className="rounded-card border border-line bg-surface p-5">
      <p className="flex items-center gap-2 font-bold">
        <HeartHandshake className="size-5 text-violet-700 dark:text-violet" aria-hidden />
        {t("title")}
      </p>
      <p className="mt-2 text-sm leading-7 text-muted">
        {t("body", { count: formatNumber(items.length, locale) })}
      </p>
      <blockquote className="mt-3 border-s-2 border-violet/50 ps-3 text-sm leading-7">
        {sample}
      </blockquote>
      <Button variant="outline" className="mt-4 w-full" onClick={() => setOpen(true)}>
        <ArrowRight aria-hidden className="rtl:rotate-180" />
        {t("review")}
      </Button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={t("dialogTitle")}
        description={t("dialogBody")}
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>
              <X aria-hidden />
              {t("cancel")}
            </Button>
            <Button variant="primary" disabled={!selected.size} loading={pending} onClick={confirm}>
              {t("send", { count: formatNumber(selected.size, locale) })}
            </Button>
          </>
        }
      >
        <ul className="flex max-h-80 flex-col gap-2 overflow-y-auto">
          {items.map((item) => (
            <li key={item.candidate_id}>
              <label className="flex cursor-pointer items-start gap-3 rounded-control p-2 hover:bg-fg/4">
                <input
                  type="checkbox"
                  className="mt-1.5 size-4 accent-violet"
                  checked={selected.has(item.candidate_id)}
                  onChange={() => toggle(item.candidate_id)}
                />
                <span className="min-w-0">
                  <span className="block font-semibold">{item.display_name}</span>
                  <span className="line-clamp-2 block text-xs leading-6 text-muted">
                    {item.message}
                  </span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      </Dialog>
    </section>
  );
}
