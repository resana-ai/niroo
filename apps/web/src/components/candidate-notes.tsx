"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { Lock } from "lucide-react";
import { useLocale, useNow, useTranslations } from "next-intl";
import { type FormEvent, useState, useTransition } from "react";
import { Editable } from "@/components/read-only";
import { addNote } from "@/lib/actions/owner";
import { relativeTime, type Locale } from "@/lib/format";

interface Note {
  id: string;
  author_name: string;
  body: string;
  created_at: string;
}

export function CandidateNotes({ candidateId, notes }: { candidateId: string; notes: Note[] }) {
  const t = useTranslations("candidate.notes");
  const locale = useLocale() as Locale;
  const now = useNow({ updateInterval: 30_000 });
  const toast = useToast();
  const [body, setBody] = useState("");
  const [pending, start] = useTransition();

  function submit(event: FormEvent) {
    event.preventDefault();
    if (pending || !body.trim()) return;
    start(async () => {
      const result = await addNote(candidateId, body.trim());
      if (result.ok) setBody((current) => (current === body ? "" : current));
      else
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
    });
  }

  return (
    <section className="rounded-card border border-line bg-surface p-5">
      <p className="flex items-center gap-2 font-bold">
        {t("title")}
        <Lock className="size-3.5 text-muted" aria-hidden />
      </p>
      <p className="mt-1 text-xs leading-6 text-muted">{t("private")}</p>
      <Editable>
        <form onSubmit={submit} className="mt-3 flex flex-col gap-2">
          <label htmlFor="note-body" className="sr-only">
            {t("label")}
          </label>
          <textarea
            id="note-body"
            rows={2}
            value={body}
            maxLength={2000}
            onChange={(event) => setBody(event.target.value)}
            placeholder={t("placeholder")}
            className="w-full resize-y rounded-control border border-line bg-bg px-3 py-2 text-sm leading-7"
          />
          <Button
            type="submit"
            size="sm"
            variant="solid"
            className="self-end"
            loading={pending}
            disabled={!body.trim()}
          >
            {t("add")}
          </Button>
        </form>
      </Editable>
      {notes.length ? (
        <ul className="mt-4 flex flex-col gap-3">
          {notes.map((note) => (
            <li key={note.id} className="rounded-control bg-fg/4 p-3 text-sm">
              <p className="whitespace-pre-line leading-7">{note.body}</p>
              <p className="mt-1 text-xs text-muted">
                {note.author_name} · {relativeTime(note.created_at, locale, now.getTime())}
              </p>
            </li>
          ))}
        </ul>
      ) : null}
    </section>
  );
}
