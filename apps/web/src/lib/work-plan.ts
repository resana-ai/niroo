import type { Hire } from "@/lib/api/types";

export type Label = readonly [string, string];

export interface WorkItem {
  id: string;
  title: string;
  detail: Label;
  action: Label;
  href: string;
  urgent: boolean;
  sort: number;
}

/** The handover contains only fixed workflow actions and counts, never record fields. */
export function summary(items: WorkItem[], fa: boolean): string {
  const counts = new Map<string, number>();
  for (const item of items) {
    const action = item.action[fa ? 1 : 0];
    counts.set(action, (counts.get(action) ?? 0) + 1);
  }
  return Array.from(
    counts,
    ([label, count]) => label + " · " + count.toLocaleString(fa ? "fa" : "en"),
  ).join("\n");
}

export function prioritize(items: WorkItem[]) {
  return [...items].sort((a, b) => Number(b.urgent) - Number(a.urgent) || a.sort - b.sort);
}

type Project = Pick<
  Hire,
  "state" | "id" | "role_title" | "headcount" | "hired_count" | "expires_at" | "always_on"
> & { counts: Pick<Hire["counts"], "pending_approvals" | "candidates"> };

const actions: Partial<Record<Hire["state"], [string, Label]>> = {
  intake: ["", ["Complete intake", "تکمیل اطلاعات استخدام"]],
  salary: ["", ["Confirm pay", "تأیید حقوق"]],
  ad_draft: ["/ad", ["Review draft", "بررسی پیش‌نویس"]],
  published: ["/ad", ["Check posting", "بررسی آگهی"]],
  collecting: ["/ad", ["Share posting", "اشتراک آگهی"]],
  screening: ["/candidates", ["Review applicants", "بررسی متقاضیان"]],
  shortlist_ready: ["/shortlist", ["Open shortlist", "بررسی فهرست منتخب"]],
  interviewing: ["/interviews", ["Plan interviews", "برنامه‌ریزی مصاحبه"]],
  deciding: ["", ["Record decision", "ثبت تصمیم"]],
  paused: ["", ["Check paused project", "بررسی پروژه متوقف"]],
};

export function projectPlan(projects: Project[], now: number): WorkItem[] {
  return projects.flatMap((project): WorkItem[] => {
    if (project.state === "completed" || project.state === "cancelled") return [];
    const approval =
      project.counts.pending_approvals > 0 || project.state === "awaiting_publish_approval";
    const deadline =
      project.expires_at && !project.always_on ? Date.parse(project.expires_at) : NaN;
    const closing = Number.isFinite(deadline) && deadline <= now + 72 * 3_600_000;
    const urgent = approval || closing || ["shortlist_ready", "deciding"].includes(project.state);
    const [destination, action] = actions[project.state] ?? ["", ["Open project", "مشاهده پروژه"]];
    const path = "/hires/" + encodeURIComponent(project.id);
    const open = Math.max(0, project.headcount - project.hired_count);
    const candidates = project.counts.candidates;
    const deadlineText: Label =
      deadline <= now ? ["Expired", "منقضی‌شده"] : ["Ends within 72h", "پایان تا ۷۲ ساعت دیگر"];
    return [
      {
        id: project.id,
        title: project.role_title || "—",
        href: approval ? "/approvals" : path + (closing ? "" : destination),
        urgent,
        sort: approval ? 0 : Number.isFinite(deadline) ? deadline : Number.MAX_SAFE_INTEGER,
        action: approval
          ? ["Check approvals", "بررسی تأییدها"]
          : closing
            ? ["Check expiry", "بررسی انقضا"]
            : action,
        detail: [
          [
            open + " open",
            candidates + (candidates === 1 ? " applicant" : " applicants"),
            closing && deadlineText[0],
          ]
            .filter(Boolean)
            .join(" · "),
          [
            open.toLocaleString("fa") + " جای خالی",
            candidates.toLocaleString("fa") + " متقاضی",
            closing && deadlineText[1],
          ]
            .filter(Boolean)
            .join(" · "),
        ],
      },
    ];
  });
}
