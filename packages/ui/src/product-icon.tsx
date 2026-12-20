import { useId } from "react";

export type Product = "niroo" | "resana";

export function NirooMark({ size = 28, title }: { size?: number; title?: string }) {
  const gradient = `niroo-${useId().replace(/:/g, "")}`;
  return (
    <svg
      width={(size * 65) / 81}
      height={size}
      viewBox="0 0 65 81"
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
    >
      <g transform="translate(-17.5,-9.5)">
        <linearGradient
          id={gradient}
          gradientUnits="userSpaceOnUse"
          x1="18"
          y1="50"
          x2="82"
          y2="50"
        >
          <stop offset="0" stopColor="#FF9A4D" />
          <stop offset="0.333" stopColor="#FF5C47" />
          <stop offset="0.667" stopColor="#8B5CF6" />
          <stop offset="1" stopColor="#38BDF8" />
        </linearGradient>
        <path d="M26 82 V24" fill="none" stroke="#FF9A4D" strokeWidth="13" strokeLinecap="round" />
        <path
          d="M40 26 L60 74"
          fill="none"
          stroke={`url(#${gradient})`}
          strokeWidth="13"
          strokeLinecap="round"
        />
        <path d="M74 76 V18" fill="none" stroke="#38BDF8" strokeWidth="13" strokeLinecap="round" />
      </g>
    </svg>
  );
}

export function ResanaMark({
  size = 28,
  animated = false,
  title,
}: {
  size?: number;
  animated?: boolean;
  title?: string;
}) {
  const gradient = `resana-${useId().replace(/:/g, "")}`;
  const pulse = animated
    ? "animate-[mark_2.6s_ease-in-out_infinite] motion-reduce:animate-none"
    : undefined;
  return (
    <svg
      width={(size * 60.5) / 80.5}
      height={size}
      viewBox="0 0 60.5 80.5"
      role={title ? "img" : undefined}
      aria-hidden={title ? undefined : true}
      aria-label={title}
    >
      <defs>
        <linearGradient
          id={gradient}
          gradientUnits="userSpaceOnUse"
          x1="18"
          y1="50"
          x2="82"
          y2="50"
        >
          <stop offset="0" stopColor="#FF9A4D" />
          <stop offset="0.333" stopColor="#FF5C47" />
          <stop offset="0.667" stopColor="#8B5CF6" />
          <stop offset="1" stopColor="#38BDF8" />
        </linearGradient>
      </defs>
      <g transform="translate(-18,-14)">
        <path
          className={pulse}
          d="M26.5 22.5 V86"
          fill="none"
          stroke="#FF9A4D"
          strokeWidth="13"
          strokeLinecap="round"
        />
        <path
          className={pulse}
          style={animated ? { animationDelay: "0.32s" } : undefined}
          d="M45 22.5 H55 A15 15 0 0 1 55 52.5 H45"
          fill="none"
          stroke={`url(#${gradient})`}
          strokeWidth="13"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          className={pulse}
          style={animated ? { animationDelay: "0.64s" } : undefined}
          d="M53 68 L70 86"
          fill="none"
          stroke="#38BDF8"
          strokeWidth="13"
          strokeLinecap="round"
        />
      </g>
    </svg>
  );
}

export function ProductIcon({
  product,
  size = 40,
  title,
}: {
  product: Product;
  size?: number;
  title?: string;
}) {
  return (
    <span
      role={title ? "img" : undefined}
      aria-label={title}
      className="relative inline-grid shrink-0 place-items-center overflow-hidden rounded-[28%] bg-[radial-gradient(circle_at_30%_22%,#151B36,#060912)] shadow-[inset_0_0_0_1px_rgb(255_255_255/0.08)]"
      style={{ width: size, height: size }}
    >
      <span
        aria-hidden
        className="absolute inset-0 bg-[radial-gradient(circle,rgb(56_189_248/0.26),rgb(255_92_71/0.09)_55%,transparent_70%)]"
      />
      {product === "niroo" ? <NirooMark size={size * 0.56} /> : <ResanaMark size={size * 0.56} />}
    </span>
  );
}

export function LoadingMark({ label }: { label: string }) {
  return (
    <div role="status" className="flex flex-col items-center gap-3 py-16 text-muted">
      <ResanaMark size={40} animated />
      <span className="text-sm">{label}</span>
    </div>
  );
}
