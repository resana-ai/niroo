"use client";

import { useTranslations } from "next-intl";

export function RequestValues({ values }: { values: Record<string, unknown> }) {
  const t = useTranslations("approvals");

  function plain(value: unknown): string {
    if (value === null || value === undefined || value === "") return "–";
    if (typeof value === "boolean") return t(value ? "yes" : "no");
    if (Array.isArray(value)) return value.map(plain).join("\n");
    if (typeof value === "object")
      return Object.entries(value)
        .map(([name, inner]) => `${label(name)}: ${plain(inner)}`)
        .join(" · ");
    const text = String(value);
    return t.has(`choice.${text}`) ? t(`choice.${text}`) : text;
  }

  function label(name: string): string {
    return t.has(`field.${name}`) ? t(`field.${name}`) : name.replaceAll("_", " ");
  }

  const rows = Object.entries(values);
  if (!rows.length) return null;
  return (
    <dl className="mt-3 grid gap-x-6 gap-y-2 text-sm sm:grid-cols-[auto_1fr]">
      {rows.map(([name, value]) => (
        <div key={name} className="contents">
          <dt className="text-muted">{label(name)}</dt>
          <dd dir="auto" className="min-w-0 whitespace-pre-line break-words">
            {plain(value)}
          </dd>
        </div>
      ))}
    </dl>
  );
}
