import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { beforeEach, expect, it, vi } from "vitest";
import { ApplyCard } from "@/components/apply-card";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import { apply, captcha } from "@/lib/actions/candidate";

const push = vi.hoisted(() => vi.fn());
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));
vi.mock("@/lib/actions/candidate", () => ({ apply: vi.fn(), captcha: vi.fn() }));
vi.mock("@/lib/pow", () => ({ solve: async () => "proof" }));

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(captcha).mockResolvedValue({ ok: true, data: { challenge: "check", difficulty: 4 } });
});

function card(text: typeof en.job.apply, open: boolean) {
  return (
    <ApplyCard
      code="source_1"
      open={open}
      bale="/bale"
      telegram="/telegram"
      logos={{ bale: null, telegram: null }}
      text={text}
    />
  );
}

it.each(["en", "fa"])("preserves %s form input through hydration and retry", async (lang) => {
  const text = (lang === "fa" ? fa : en).job.apply;
  const view = card(text, true);
  const host = document.createElement("div");
  document.body.append(host);
  host.innerHTML = renderToString(view);
  const initial = within(host);
  const name = initial.getByRole("textbox", { name: text.name }) as HTMLInputElement;
  const phone = initial.getByRole("textbox", { name: text.phone }) as HTMLInputElement;
  const submit = initial.getByRole("button", { name: text.start });
  expect(initial.getByRole("heading", { name: text.title })).toBeVisible();
  expect(initial.getByRole("link", { name: text.bale })).toHaveAttribute("href", "/bale");
  expect(initial.getByRole("link", { name: text.telegram })).toHaveAttribute("href", "/telegram");
  expect(submit).toBeDisabled();
  name.value = "  Sam  ";
  phone.value = "۱۲۳";
  render(view, { container: host, hydrate: true });
  expect(submit).toBeEnabled();
  expect(name).toHaveValue("  Sam  ");
  fireEvent.click(submit);
  expect(screen.getByRole("alert")).toHaveTextContent(text.phoneInvalid);
  expect(captcha).not.toHaveBeenCalled();

  fireEvent.change(name, { target: { value: " S " } });
  expect(submit).toBeDisabled();
  fireEvent.change(name, { target: { value: "  Sam  " } });
  fireEvent.change(phone, { target: { value: "۰۹۱۲ ۳۴۵-۶۷۸۹" } });
  vi.mocked(apply).mockResolvedValueOnce({ ok: false, problem: { detail: "Unavailable" } });
  fireEvent.click(submit);
  expect(submit).toBeDisabled();
  await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Unavailable"));
  expect(apply).toHaveBeenCalledWith("source_1", "Sam", "09123456789", {
    challenge: "check",
    nonce: "proof",
  });
  expect(phone).toHaveValue("۰۹۱۲ ۳۴۵-۶۷۸۹");
  expect(push).not.toHaveBeenCalled();
  fireEvent.change(phone, { target: { value: "" } });
  vi.mocked(apply).mockResolvedValueOnce({ ok: true, data: { token: "chat_test", resumed: true } });
  fireEvent.click(submit);
  await waitFor(() => expect(push).toHaveBeenCalledWith("/c/chat_test"));
  expect(apply).toHaveBeenLastCalledWith("source_1", "Sam", null, expect.anything());
  expect(apply).toHaveBeenCalledTimes(2);
});

it("renders a closed job without mounting any application control", () => {
  const text = en.job.apply;
  render(card(text, false));
  expect(screen.getByText(text.closedTitle)).toBeVisible();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
  expect(captcha).not.toHaveBeenCalled();
});
