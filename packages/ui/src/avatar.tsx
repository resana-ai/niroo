import { cx } from "./cx";

const palette = [
  "bg-copper/25 text-copper-700 dark:text-copper",
  "bg-sky/20 text-accent",
  "bg-violet/20 text-violet-700 dark:text-violet",
  "bg-red-copper/15 text-red-copper-700 dark:text-red-copper",
];

export function Avatar({
  name,
  size = 40,
  className,
}: {
  name: string;
  size?: number;
  className?: string;
}) {
  const letters =
    name
      .trim()
      .split(/\s+/)
      .map((part) => part[0] ?? "")
      .join("")
      .slice(0, 2) || "؟";
  const hash = [...name].reduce((sum, char) => sum + char.charCodeAt(0), 0);
  return (
    <span
      aria-hidden
      className={cx(
        "inline-grid shrink-0 place-items-center rounded-full font-bold dark:brightness-125",
        palette[hash % palette.length],
        className,
      )}
      style={{ width: size, height: size, fontSize: size * 0.38 }}
    >
      {letters}
    </span>
  );
}
