import { useId } from "react";
import { useLocale } from "next-intl";
import { formatNumber, type Locale } from "@/lib/format";

export function ScoreRing({
  score,
  label,
  size = 76,
}: {
  score: number;
  label: string;
  size?: number;
}) {
  const locale = useLocale() as Locale;
  const gradient = useId();
  const value = Math.max(0, Math.min(1, score));
  const shown = formatNumber(Math.round(value * 100), locale);
  const radius = size / 2 - 6;
  const circumference = 2 * Math.PI * radius;
  return (
    <figure className="flex shrink-0 flex-col items-center gap-1">
      <div className="relative" style={{ width: size, height: size }}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="-rotate-90"
          aria-hidden
        >
          <defs>
            <linearGradient id={gradient} x1="0" x2="1" y1="0" y2="1">
              <stop offset="0%" stopColor="var(--color-copper)" />
              <stop offset="50%" stopColor="var(--color-violet)" />
              <stop offset="100%" stopColor="var(--color-sky)" />
            </linearGradient>
          </defs>
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="currentColor"
            strokeWidth="7"
            className="text-fg/8"
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={`url(#${gradient})`}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - value)}
            style={{ transition: "stroke-dashoffset 700ms var(--ease-flow)" }}
          />
        </svg>
        <span className="absolute inset-0 grid place-items-center text-xl font-bold tabular-nums">
          {shown}
        </span>
      </div>
      <figcaption className="text-xs text-muted">
        <span className="sr-only">{shown} </span>
        {label}
      </figcaption>
    </figure>
  );
}
