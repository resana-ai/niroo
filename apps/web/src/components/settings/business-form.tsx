"use client";

import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Field, Input, Select, Textarea } from "@resana/ui/field";
import { Segmented } from "@resana/ui/segmented";
import { useToast } from "@resana/ui/toast";
import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useState, useTransition } from "react";
import { Panel } from "@/components/settings/panel";
import { updateBusiness } from "@/lib/actions/settings";
import type { Business } from "@/lib/api/types";
import { formatNumber, type Locale } from "@/lib/format";

const INDUSTRIES = [
  "cafe_restaurant",
  "retail",
  "office",
  "workshop",
  "clinic",
  "startup",
  "other",
] as const;
const SIZES = ["1-5", "6-10", "11-20", "21-50"] as const;
const RETENTION = [1, 3, 6] as const;

type Industry = (typeof INDUSTRIES)[number];
type Size = (typeof SIZES)[number];

export function BusinessForm({ business }: { business: Business }) {
  const t = useTranslations("settings.business");
  const start = useTranslations("start");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [version, setVersion] = useState(business.version);
  const [form, setForm] = useState({
    name: business.name,
    city: business.city,
    area: business.area ?? "",
    address: business.address ?? "",
    industry: (INDUSTRIES as readonly string[]).includes(business.industry)
      ? (business.industry as Industry)
      : "other",
    size: (SIZES as readonly string[]).includes(business.size) ? (business.size as Size) : "1-5",
    tone: business.tone === "formal" ? "formal" : "friendly",
    retention_months: business.retention_months,
  });
  const [pending, run] = useTransition();
  const set = <K extends keyof typeof form>(key: K, value: (typeof form)[K]) =>
    setForm((current) => ({ ...current, [key]: value }));

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const result = await updateBusiness(
        {
          ...form,
          area: form.area || null,
          address: form.address || null,
          tone: form.tone as "friendly" | "formal",
        },
        version,
      );
      if (result.ok) {
        setVersion(result.data.version);
        toast.show(t("saved"), { tone: "success" });
      } else {
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  return (
    <form onSubmit={submit}>
      <Panel
        title={t("title")}
        description={t("description")}
        footer={
          <Button type="submit" variant="primary" loading={pending}>
            {t("save")}
          </Button>
        }
      >
        <div className="mb-5 flex flex-wrap gap-2">
          <Badge tone={business.verified_phone ? "success" : "copper"} dot>
            {business.verified_phone ? t("phoneVerified") : t("phoneNotVerified")}
          </Badge>
          <Badge tone="violet">
            {t("plan", {
              plan: t.has(`plans.${business.plan}`) ? t(`plans.${business.plan}`) : business.plan,
            })}
          </Badge>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={start("fields.name")}>
            {(props) => (
              <Input
                {...props}
                value={form.name}
                onChange={(event) => set("name", event.target.value)}
                required
              />
            )}
          </Field>
          <Field label={start("fields.city")}>
            {(props) => (
              <Input
                {...props}
                value={form.city}
                onChange={(event) => set("city", event.target.value)}
                required
              />
            )}
          </Field>
          <Field label={start("fields.area")} hint={start("hints.area")}>
            {(props) => (
              <Input
                {...props}
                value={form.area}
                onChange={(event) => set("area", event.target.value)}
              />
            )}
          </Field>
          <Field label={start("fields.industry")}>
            {(props) => (
              <Select
                {...props}
                value={form.industry}
                onChange={(event) => set("industry", event.target.value as Industry)}
              >
                {INDUSTRIES.map((key) => (
                  <option key={key} value={key}>
                    {start(`industries.${key}`)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={start("fields.size")}>
            {(props) => (
              <Select
                {...props}
                value={form.size}
                onChange={(event) => set("size", event.target.value as Size)}
              >
                {SIZES.map((key) => (
                  <option key={key} value={key}>
                    {start("sizeOption", {
                      size: key.replace(/\d+/g, (n) => formatNumber(Number(n), locale)),
                    })}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <div className="flex flex-col gap-1.5">
            <span className="text-sm font-medium">{start("fields.tone")}</span>
            <Segmented
              label={start("fields.tone")}
              value={form.tone}
              onChange={(value) => set("tone", value)}
              options={[
                { value: "friendly", label: start("tones.friendly") },
                { value: "formal", label: start("tones.formal") },
              ]}
            />
          </div>
          <Field label={t("address")} hint={t("addressHint")} className="sm:col-span-2">
            {(props) => (
              <Textarea
                {...props}
                rows={2}
                value={form.address}
                onChange={(event) => set("address", event.target.value)}
              />
            )}
          </Field>
          <Field label={t("retention")} hint={t("retentionHint")}>
            {(props) => (
              <Select
                {...props}
                value={form.retention_months}
                onChange={(event) => set("retention_months", Number(event.target.value))}
              >
                {RETENTION.map((months) => (
                  <option key={months} value={months}>
                    {t("months", { count: formatNumber(months, locale) })}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </div>
      </Panel>
    </form>
  );
}
