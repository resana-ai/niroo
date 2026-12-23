"use client";

import { useState } from "react";

type Project = { value: string; label: string };

// Isolate each phrase so Persian names cannot reorder the code in a native option.
function projectLabel(row: Project) {
  return [...row.label.split(" · "), row.value.slice(-6)]
    .map((part) => `\u2068${part}\u2069`)
    .join(" · ");
}

function normalized(input: string) {
  return input
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[يى]/g, "ی")
    .replace(/ك/g, "ک")
    .replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) & 15))
    .replace(/[\u064b-\u065f\u0640]/g, "")
    .replace(/\u200c/g, " ");
}

/** Narrow a long list without silently switching the Copilot or payroll context. */
export function ProjectSelect({
  label,
  items,
  value,
  choose,
  fa = false,
}: {
  label: string;
  items: Project[];
  value: string;
  choose: (id: string) => void;
  fa?: boolean;
}) {
  const [text, setText] = useState("");
  const q = normalized(text).trim();
  const words = q.split(/\s+/);
  const matches = q
    ? items.filter((row) => {
        const key = normalized(row.label + " " + row.value);
        return words.every((word) => key.includes(word));
      })
    : items;
  const chosen = items.find((row) => row.value === value);
  const pinned = chosen && !matches.includes(chosen);
  const visible = pinned ? [chosen, ...matches] : matches;
  const placeholder = fa ? "جستجوی عنوان، شهر، مدیر یا شناسه" : "Search title, city, manager or ID";
  return (
    <div className="grid min-w-0 flex-1 gap-1">
      {items.length > 1 || text ? (
        <input
          type="search"
          className="min-w-0 w-full"
          maxLength={120}
          dir="auto"
          aria-label={placeholder}
          placeholder={placeholder}
          value={text}
          onChange={(event) => setText(event.target.value)}
        />
      ) : null}
      <select
        className="min-w-0 w-full max-w-full"
        aria-label={label}
        dir="auto"
        value={value}
        onChange={(event) => {
          choose(event.target.value);
          setText("");
        }}
      >
        {visible.map((row) => (
          <option key={row.value} value={row.value}>
            {projectLabel(row)}
          </option>
        ))}
      </select>
      {chosen && items.length > 1 ? (
        <small className="break-words text-muted">
          {fa ? "انتخاب فعلی" : "Selected"} · {projectLabel(chosen)}
        </small>
      ) : null}
      {q ? (
        <small role="status">
          {fa
            ? `${matches.length.toLocaleString("fa")} نتیجه`
            : matches.length === 1
              ? "1 match"
              : `${matches.length} matches`}
          {pinned ? (fa ? " · انتخاب فعلی حفظ شد" : " · Current selection kept") : ""}
        </small>
      ) : null}
    </div>
  );
}
