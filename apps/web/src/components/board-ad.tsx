import { Bot, ExternalLink, TriangleAlert } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { BoardAdActions } from "@/components/board-ad-actions";
import type { CompanionTask, Publication } from "@/lib/api/types";
import { formatDateTime, type Locale } from "@/lib/format";

const OPEN = new Set(["queued", "claimed", "running", "attention"]);
const KINDS = new Set(["publish_job", "remove_job", "sync_applicants"]);

function attentionText(task: CompanionTask): string | null {
  const attention = task.attention as {
    message?: unknown;
    reason?: unknown;
    code?: unknown;
  } | null;
  const said = attention?.message ?? attention?.reason ?? attention?.code ?? task.error;
  return typeof said === "string" && said ? said : null;
}

function web(value: unknown): string | null {
  return typeof value === "string" && /^https?:\/\//.test(value) ? value : null;
}

/** A job board ad the browser paired with the business posts, reads and closes. */
export async function BoardAd({
  hireId,
  publication,
  tasks,
}: {
  hireId: string;
  publication: Publication;
  tasks: CompanionTask[];
}) {
  const t = await getTranslations("hire.boards");
  const lang = (await getLocale()) as Locale;
  const links = (publication.board_links ?? {}) as Record<string, unknown>;
  const view = web(publication.url);
  const manage = web(links.manage_url);
  const applicants = web(links.applicants_url);
  const open = tasks.filter(
    (task) => task.publication_id === publication.id && OPEN.has(task.status),
  );
  const live = publication.status === "published";
  return (
    <div className="flex w-full flex-col gap-2 ps-0.5 text-sm">
      {open.map((task) => {
        const kind = KINDS.has(task.kind) ? task.kind : "publish_job";
        const waiting = task.status === "attention";
        return (
          <p
            key={task.id}
            className={
              waiting
                ? "flex items-start gap-1.5 text-copper-700 dark:text-copper"
                : "flex items-start gap-1.5 text-muted"
            }
          >
            {waiting ? (
              <TriangleAlert className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            ) : (
              <Bot className="mt-0.5 size-3.5 shrink-0" aria-hidden />
            )}
            <span>
              {waiting
                ? t("attention", { message: attentionText(task) ?? t(`kinds.${kind}.queued`) })
                : t(`kinds.${kind}.${task.status === "queued" ? "queued" : "working"}`)}
              {!waiting && task.progress ? ` · ${task.progress}` : ""}
            </span>
          </p>
        );
      })}
      {publication.status === "failed" && publication.error ? (
        <p className="text-red-copper-700 dark:text-red-copper">{publication.error}</p>
      ) : null}
      {view || manage || applicants || live || publication.status === "failed" ? (
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          {view ? (
            <a
              href={view}
              target="_blank"
              rel="noopener"
              className="inline-flex items-center gap-1 font-semibold text-accent hover:underline"
            >
              <ExternalLink className="size-3.5" aria-hidden />
              {t("view")}
            </a>
          ) : null}
          {manage ? (
            <a
              href={manage}
              target="_blank"
              rel="noopener"
              className="font-semibold text-accent hover:underline"
            >
              {t("manage")}
            </a>
          ) : null}
          {applicants ? (
            <a
              href={applicants}
              target="_blank"
              rel="noopener"
              className="font-semibold text-accent hover:underline"
            >
              {t("applicants")}
            </a>
          ) : null}
          {live ? (
            <span className="text-muted">
              {publication.synced_at
                ? t("synced", { when: formatDateTime(publication.synced_at, lang) })
                : t("neverSynced")}
            </span>
          ) : null}
          {live || publication.status === "failed" ? (
            <BoardAdActions
              hireId={hireId}
              publicationId={publication.id}
              canRead={live && Boolean(applicants)}
            />
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
