"use client";

import { Button } from "@resana/ui/button";
import { Field, Input, Select } from "@resana/ui/field";
import { Segmented } from "@resana/ui/segmented";
import { Stepper } from "@resana/ui/stepper";
import { ArrowLeft, Check, Clock, Link2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, type ReactNode, useState, useTransition } from "react";
import { useRouter } from "@/i18n/navigation";
import { type BusinessForm, createBusiness, linkTokens } from "@/lib/actions/session";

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

export function Onboarding({
  hasBusiness,
  name,
  logos,
}: {
  hasBusiness: boolean;
  name: string;
  logos: { bale: ReactNode; telegram: ReactNode };
}) {
  const t = useTranslations("start");
  const router = useRouter();
  const [step, setStep] = useState<"business" | "connect">(hasBusiness ? "connect" : "business");
  const [form, setForm] = useState<BusinessForm>({
    name: "",
    city: "",
    industry: "cafe_restaurant",
    size: "1-5",
    area: "",
    tone: "friendly",
  });
  const [error, setError] = useState<string | null>(null);
  const [links, setLinks] = useState<{ bale: string; telegram: string } | null>(null);
  const [pending, start] = useTransition();

  function submit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    start(async () => {
      const result = await createBusiness(form);
      if (!result.ok) {
        setError(result.problem.detail ?? result.problem.title ?? t("failed"));
        return;
      }
      setStep("connect");
      const tokens = await linkTokens();
      if (tokens.ok) setLinks(tokens.data);
    });
  }

  function loadLinks() {
    start(async () => {
      const tokens = await linkTokens();
      if (tokens.ok) setLinks(tokens.data);
    });
  }

  return (
    <div className="flex flex-col gap-8">
      <div className="animate-rise">
        <h1 className="text-3xl font-bold">
          {name ? t("welcomeName", { name: name.split(" ")[0] ?? name }) : t("welcome")}
        </h1>
        <p className="mt-2 text-muted">{t("intro")}</p>
      </div>
      <Stepper
        label={t("progress")}
        current={step}
        steps={[
          { key: "business", label: t("steps.business") },
          { key: "connect", label: t("steps.connect") },
        ]}
      />
      {step === "business" ? (
        <form
          onSubmit={submit}
          className="grid animate-pop gap-5 rounded-card border border-line bg-surface p-6 shadow-soft sm:grid-cols-2"
        >
          <Field label={t("fields.name")} className="sm:col-span-2">
            {(props) => (
              <Input
                {...props}
                required
                minLength={2}
                value={form.name}
                placeholder={t("placeholders.name")}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            )}
          </Field>
          <Field label={t("fields.city")}>
            {(props) => (
              <Input
                {...props}
                required
                minLength={2}
                value={form.city}
                placeholder={t("placeholders.city")}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
              />
            )}
          </Field>
          <Field label={t("fields.area")} hint={t("hints.area")}>
            {(props) => (
              <Input
                {...props}
                value={form.area}
                placeholder={t("placeholders.area")}
                onChange={(e) => setForm({ ...form, area: e.target.value })}
              />
            )}
          </Field>
          <Field label={t("fields.industry")}>
            {(props) => (
              <Select
                {...props}
                value={form.industry}
                onChange={(e) =>
                  setForm({ ...form, industry: e.target.value as BusinessForm["industry"] })
                }
              >
                {INDUSTRIES.map((key) => (
                  <option key={key} value={key}>
                    {t(`industries.${key}`)}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label={t("fields.size")}>
            {(props) => (
              <Select
                {...props}
                value={form.size}
                onChange={(e) => setForm({ ...form, size: e.target.value as BusinessForm["size"] })}
              >
                {SIZES.map((key) => (
                  <option key={key} value={key}>
                    {t("sizeOption", { size: key })}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <div className="flex flex-col gap-2 sm:col-span-2">
            <span className="text-sm font-medium">{t("fields.tone")}</span>
            <Segmented
              label={t("fields.tone")}
              value={form.tone}
              onChange={(tone) => setForm({ ...form, tone })}
              options={[
                { value: "friendly", label: t("tones.friendly") },
                { value: "formal", label: t("tones.formal") },
              ]}
            />
          </div>
          {error ? (
            <p
              role="alert"
              className="text-sm text-red-copper-700 dark:text-red-copper sm:col-span-2"
            >
              {error}
            </p>
          ) : null}
          <div className="sm:col-span-2">
            <Button type="submit" variant="primary" size="lg" loading={pending}>
              {t("create")}
              <ArrowLeft className="size-5 ltr:rotate-180" aria-hidden />
            </Button>
          </div>
        </form>
      ) : (
        <div className="flex animate-pop flex-col gap-5 rounded-card border border-line bg-surface p-6 shadow-soft">
          <div className="flex items-center gap-3">
            <span className="grid size-10 place-items-center rounded-full bg-success/15 text-success-700 dark:text-success">
              <Check className="size-5" aria-hidden />
            </span>
            <div>
              <h2 className="text-lg font-bold">
                <Link2
                  aria-hidden
                  className="me-2 inline-block size-4 shrink-0 align-[-0.15em] text-muted"
                />
                {t("connectTitle")}
              </h2>
              <p className="text-sm text-muted">{t("connectBody")}</p>
            </div>
          </div>
          {links ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <a
                href={links.bale}
                target="_blank"
                rel="noopener noreferrer"
                className="flex h-14 items-center justify-center gap-2 rounded-control border border-line bg-surface font-bold hover:bg-fg/5"
              >
                {logos.bale}
                {t("connectBale")}
              </a>
              <a
                href={links.telegram}
                target="_blank"
                rel="noopener noreferrer"
                className="flex h-14 items-center justify-center gap-2 rounded-control border border-line bg-surface font-bold hover:bg-fg/5"
              >
                {logos.telegram}
                {t("connectTelegram")}
              </a>
            </div>
          ) : (
            <Button variant="outline" loading={pending} onClick={loadLinks}>
              {t("showLinks")}
            </Button>
          )}
          <p className="text-xs text-muted">{t("linkExpiry")}</p>
          <div className="flex flex-wrap gap-3 border-t border-line pt-5">
            <Button variant="primary" onClick={() => router.push("/hires/new")}>
              {t("firstHire")}
              <ArrowLeft className="size-4 ltr:rotate-180" aria-hidden />
            </Button>
            <Button variant="ghost" onClick={() => router.push("/")}>
              <Clock aria-hidden />
              {t("later")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
