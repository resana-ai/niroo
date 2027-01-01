import { SectionTitle } from "@resana/ui/section-title";
import { Field, Input } from "@resana/ui/field";
import { ClipboardPen, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import type { Copy } from "@/lib/copy";
import { ApplyForm } from "./apply-form";

export function ApplyCard({
  code,
  open,
  bale,
  telegram,
  text,
  logos,
}: {
  code: string;
  open: boolean;
  bale: string;
  telegram: string;
  text: Copy["job"]["apply"];
  /** Drawn on the server: the logos stay out of the public page's script. */
  logos: { bale: ReactNode; telegram: ReactNode };
}) {
  if (!open) {
    return (
      <section className="rounded-card border border-line bg-surface p-5 text-center">
        <p className="font-bold">{text.closedTitle}</p>
        <p className="mt-1 text-sm text-muted">{text.closedBody}</p>
      </section>
    );
  }

  return (
    <section className="animate-rise rounded-card p-5 shadow-glow ring-flow sm:p-6">
      <SectionTitle className="text-lg font-bold" icon={<ClipboardPen aria-hidden />}>
        {text.title}
      </SectionTitle>
      <p className="mt-1 text-sm leading-7 text-muted">{text.body}</p>
      <ApplyForm
        code={code}
        text={{
          phoneInvalid: text.phoneInvalid,
          failed: text.failed,
          start: text.start,
          proving: text.proving,
          sending: text.sending,
        }}
      >
        <Field label={text.name}>
          {(props) => <Input {...props} name="name" autoComplete="name" required minLength={2} />}
        </Field>
        <Field label={text.phone}>
          {(props) => (
            <Input
              {...props}
              name="phone"
              inputMode="tel"
              autoComplete="tel"
              dir="ltr"
              className="latin text-start"
              placeholder={text.phonePlaceholder}
            />
          )}
        </Field>
      </ApplyForm>
      <p className="mt-4 flex items-start gap-2 text-xs leading-6 text-muted">
        <ShieldCheck
          className="mt-0.5 size-4 shrink-0 text-success-700 dark:text-success"
          aria-hidden
        />
        {text.privacy}
      </p>
      <p className="mt-2 text-xs leading-6 text-muted">{text.already}</p>
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4 text-sm">
        <span className="text-muted">{text.orMessenger}</span>
        <a
          href={bale}
          className="inline-flex h-10 items-center gap-2 rounded-full border border-line bg-surface ps-1.5 pe-3.5 font-semibold hover:bg-fg/5"
        >
          {logos.bale}
          {text.bale}
        </a>
        <a
          href={telegram}
          className="inline-flex h-10 items-center gap-2 rounded-full border border-line bg-surface ps-1.5 pe-3.5 font-semibold hover:bg-fg/5"
        >
          {logos.telegram}
          {text.telegram}
        </a>
      </div>
    </section>
  );
}
