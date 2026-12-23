/** Screen the runtime setting before passing any value to a client component. */
export function copilotEndpoint(base: string | undefined): string | undefined {
  if (!base) return undefined;
  let url: URL;
  try {
    url = new URL(base);
  } catch {
    return undefined;
  }
  if (url.username || url.password || url.search || url.hash || url.pathname !== "/copilot")
    return undefined;
  if (
    url.protocol !== "https:" &&
    !(url.protocol === "http:" && ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname))
  )
    return undefined;
  return url.href;
}

/** Only accept an explicitly configured Core endpoint and a verified organization.
 * Send the hire_id in the fragment so the HTTP request and referrer omit it. */
export function launchUrl(
  base: string | undefined,
  org: string | null | undefined,
  value: string,
  lang: "en" | "fa",
): string | null {
  if (
    !base ||
    !org ||
    !/^org_[A-Za-z0-9]{10,48}$/.test(org) ||
    !/^hire_[A-Za-z0-9]{10,48}$/.test(value)
  )
    return null;
  const endpoint = copilotEndpoint(base);
  if (!endpoint) return null;
  const url = new URL(endpoint);
  url.search = new URLSearchParams({ org, lang, playbook: "niroo_hire" }).toString();
  url.hash = new URLSearchParams({ hire_id: value }).toString();
  return url.href;
}

/** These Core workflows use only fixed public labels and an authorized organization.
 * A command-menu search filters them locally and never becomes part of the link. */
export function reviewLinks(
  base: string | undefined,
  org: string | null | undefined,
  lang: "en" | "fa",
  days = "30",
) {
  const endpoint = copilotEndpoint(base);
  if (!endpoint || !org || !/^org_[A-Za-z0-9]{10,48}$/.test(org)) return [];
  const period = ["7", "30", "90"].includes(days) ? days : "30";
  const fa = lang === "fa";
  return [
    {
      playbook: "pipeline_insights",
      label: fa ? "تحلیل جذب با هوش مصنوعی" : "AI hiring review",
      detail: fa
        ? "دستیار تعداد درخواست‌ها و مرحله‌های فعلی را بررسی می‌کند و کار بعدی را پیشنهاد می‌دهد."
        : "Review recent submissions and their current stages. Ask AI to suggest one next step.",
    },
    {
      playbook: "pipeline_snapshot",
      label: fa ? "آمار و ابزارهای متصل" : "Hiring activity",
      detail: fa
        ? "تعداد درخواست‌ها و ابزارهای متصل به سازمان را بدون هوش مصنوعی ببینید."
        : "See application counts and connected products without using an AI model.",
    },
    {
      playbook: "market_comparison",
      label: fa ? "مقایسه با بازار کار" : "Market comparison",
      detail: fa
        ? "عنوان عمومی شغل را در دستیار وارد کنید و آگهی‌ها و پروژه‌های مشابه را مقایسه کنید."
        : "Enter a public role in Copilot to compare job ads and freelance projects.",
    },
  ].map((item) => {
    const url = new URL(endpoint);
    url.search = new URLSearchParams({ org, lang, playbook: item.playbook }).toString();
    if (item.playbook !== "market_comparison") url.searchParams.set("days", period);
    return { ...item, href: url.href };
  });
}

/** Rebuild the command list using only the trusted workspace in the signed-in shell link. */
export function menuLinks(href: string | null | undefined, lang: "en" | "fa") {
  if (!href) return [];
  let url: URL;
  try {
    url = new URL(href);
  } catch {
    return [];
  }
  const org = url.searchParams.get("org");
  url.search = "";
  url.hash = "";
  return reviewLinks(url.href, org, lang);
}
