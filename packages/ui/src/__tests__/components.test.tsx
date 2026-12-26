import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { Button } from "../button";
import { Field, Input } from "../field";
import { Progress } from "../progress";
import { Segmented } from "../segmented";
import { Stepper } from "../stepper";
import { Switch } from "../switch";

function Choice() {
  const [value, setValue] = useState<"interview" | "later" | "no" | null>(null);
  return (
    <div dir="rtl">
      <Segmented
        label="انتخاب"
        value={value}
        onChange={setValue}
        options={[
          { value: "interview", label: "مصاحبه" },
          { value: "later", label: "بعداً" },
          { value: "no", label: "نه" },
        ]}
      />
    </div>
  );
}

test("segmented control is a keyboard radiogroup that follows RTL arrows", async () => {
  const user = userEvent.setup();
  render(<Choice />);
  const group = screen.getByRole("radiogroup", { name: "انتخاب" });
  expect(group).toBeInTheDocument();
  await user.click(screen.getByRole("radio", { name: "مصاحبه" }));
  expect(screen.getByRole("radio", { name: "مصاحبه" })).toHaveAttribute("aria-checked", "true");
  await user.keyboard("{ArrowLeft}");
  expect(screen.getByRole("radio", { name: "بعداً" })).toHaveAttribute("aria-checked", "true");
});

test("switch reports its state to assistive tech", async () => {
  const user = userEvent.setup();
  function Toggle() {
    const [on, setOn] = useState(false);
    return <Switch label="پیام دریافت خودکار" checked={on} onChange={setOn} />;
  }
  render(<Toggle />);
  const toggle = screen.getByRole("switch", { name: "پیام دریافت خودکار" });
  expect(toggle).toHaveAttribute("aria-checked", "false");
  await user.click(toggle);
  expect(toggle).toHaveAttribute("aria-checked", "true");
});

test("fields wire labels, hints and errors", () => {
  render(
    <Field label="نام کسب‌وکار" hint="همان که کاندیدها می‌بینند" error="نام لازم است">
      {(props) => <Input {...props} />}
    </Field>,
  );
  const input = screen.getByLabelText("نام کسب‌وکار");
  expect(input).toHaveAttribute("aria-invalid", "true");
  expect(input.getAttribute("aria-describedby")).toContain("hint");
  expect(screen.getByRole("alert")).toHaveTextContent("نام لازم است");
});

test("buttons show progress while loading", () => {
  render(<Button loading>انتشار</Button>);
  const button = screen.getByRole("button", { name: "انتشار" });
  expect(button).toBeDisabled();
  expect(button).toHaveAttribute("aria-busy", "true");
});

test("stepper marks the current step and progress has values", () => {
  render(
    <>
      <Stepper
        label="مراحل"
        current="b"
        steps={[
          { key: "a", label: "الف" },
          { key: "b", label: "ب" },
          { key: "c", label: "پ" },
        ]}
      />
      <Progress label="پیشرفت" value={3} max={6} />
    </>,
  );
  expect(screen.getByText("ب").closest("li")).toHaveAttribute("aria-current", "step");
  expect(screen.getByRole("progressbar", { name: "پیشرفت" })).toHaveAttribute("aria-valuenow", "3");
});
