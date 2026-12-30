import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { LocaleSwitch } from "@/components/locale-switch";

test.each([
  ["en", "fa", "FA", "نمایش به فارسی"],
  ["fa", "en", "EN", "Switch to English"],
])("the %s language button announces its visible code and destination", (from, to, code, title) => {
  render(<LocaleSwitch locale={from} />);
  const button = screen.getByRole("button");
  expect(button).toHaveTextContent(code);
  expect(button).toHaveAccessibleName(new RegExp("^" + code + ".*" + title));
  expect(button).toHaveAttribute("lang", to);
  expect(button).toHaveAttribute("title", title);
});
