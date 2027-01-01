"use client";

import { Button } from "@resana/ui/button";
import { Segmented } from "@resana/ui/segmented";
import { Switch } from "@resana/ui/switch";
import { useToast } from "@resana/ui/toast";
import { useTranslations } from "next-intl";
import { useRef, useState, useTransition } from "react";
import { Refine } from "@/components/refine";
import { Panel } from "@/components/settings/panel";
import { saveTemplates } from "@/lib/actions/settings";
import type { components } from "@/lib/api/schema";

type Templates = components["schemas"]["TemplatesIO"];
type Item = components["schemas"]["TemplateIO"];

const PLACEHOLDERS = ["name", "business", "role", "when", "place"] as const;
const AUTO = new Set(["ack", "reviewing"]);
const TEMPLATE_LIMIT = 1000;

export function TemplatesForm({ initial }: { initial: Templates }) {
  const t = useTranslations("settings.templates");
  const start = useTranslations("start");
  const toast = useToast();
  const [tone, setTone] = useState<"friendly" | "formal">(initial.tone ?? "friendly");
  const [items, setItems] = useState<Item[]>(initial.items);
  const [problems, setProblems] = useState<Record<string, string[]>>({});
  const [pending, run] = useTransition();
  const revision = useRef(0);

  function update(kind: string, patch: Partial<Item>) {
    revision.current += 1;
    setItems((current) =>
      current.map((item) => (item.kind === kind ? { ...item, ...patch } : item)),
    );
  }

  function save() {
    if (pending) return;
    const submitted = revision.current;
    run(async () => {
      const result = await saveTemplates({ tone, items });
      if (result.ok) {
        setProblems({});
        if (revision.current === submitted) {
          setItems(result.data.items);
          toast.show(t("saved"), { tone: "success" });
        } else {
          toast.show(t("editsPending"));
        }
      } else {
        setProblems((result.problem.problems as Record<string, string[]> | undefined) ?? {});
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  function explain(problem: string): string {
    const [kind, value] = problem.split(":");
    if (kind === "missing") return t("problems.missing", { phrase: value ?? "" });
    if (kind === "forbidden") return t("problems.forbidden", { word: value ?? "" });
    return t("problems.placeholders");
  }

  return (
    <Panel
      title={t("title")}
      description={t("description")}
      footer={
        <Button variant="primary" loading={pending} onClick={save}>
          {t("save")}
        </Button>
      }
    >
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <span className="text-sm font-medium">{start("fields.tone")}</span>
        <Segmented<"friendly" | "formal">
          label={start("fields.tone")}
          value={tone}
          onChange={(value) => {
            if (tone !== value) revision.current += 1;
            setTone(value);
          }}
          options={[
            { value: "friendly", label: start("tones.friendly") },
            { value: "formal", label: start("tones.formal") },
          ]}
        />
      </div>
      <p className="mb-5 flex flex-wrap items-center gap-1.5 text-xs text-muted">
        {t("placeholders")}
        {PLACEHOLDERS.map((key) => (
          <code
            key={key}
            className="latin rounded bg-fg/6 px-1.5 py-0.5"
            title={t(`placeholder.${key}`)}
          >
            {`{${key}}`}
          </code>
        ))}
      </p>
      <div className="flex flex-col gap-5">
        {items.map((item) => {
          const issues = problems[item.kind] ?? [];
          return (
            <div key={item.kind} className="flex flex-col gap-2">
              <label htmlFor={`tpl-${item.kind}`} className="text-sm font-bold">
                {t(`kinds.${item.kind}`)}
              </label>
              <textarea
                id={`tpl-${item.kind}`}
                rows={3}
                maxLength={TEMPLATE_LIMIT}
                value={item.body}
                aria-invalid={issues.length ? true : undefined}
                onChange={(event) => update(item.kind, { body: event.target.value })}
                className="w-full rounded-control border border-line bg-bg px-3.5 py-2.5 font-sans text-[15px] leading-8 aria-invalid:border-red-copper"
              />
              <Refine
                surface="message_template"
                field="Message template sent to applicants"
                facts={{ kind: item.kind, tone }}
                actions={["clearer", "shorten", "friendly", "formal", "fix"]}
                value={item.body}
                maxLength={TEMPLATE_LIMIT}
                onChange={(body) => update(item.kind, { body })}
              />
              {issues.length ? (
                <ul role="alert" className="text-xs text-red-copper-700 dark:text-red-copper">
                  {issues.map((issue) => (
                    <li key={issue}>{explain(issue)}</li>
                  ))}
                </ul>
              ) : null}
              {AUTO.has(item.kind) ? (
                <Switch
                  checked={item.approved_for_auto ?? false}
                  onChange={(on) => update(item.kind, { approved_for_auto: on })}
                  label={t("auto")}
                  description={t("autoHint")}
                />
              ) : null}
            </div>
          );
        })}
      </div>
    </Panel>
  );
}
