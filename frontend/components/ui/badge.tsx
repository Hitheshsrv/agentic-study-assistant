import { HTMLAttributes } from "react";
import clsx from "clsx";

type BadgeTone = "neutral" | "active" | "success" | "error";

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: "bg-ink-800 text-ink-300 border-ink-600",
  active: "bg-signal/10 text-signal border-signal/40",
  success: "bg-signal/10 text-signal border-signal/30",
  error: "bg-red-500/10 text-red-400 border-red-500/30",
};

export function Badge({ className, tone = "neutral", ...props }: BadgeProps) {
  return (
    <span
      className={clsx(
        "inline-flex items-center gap-1.5 rounded-sm border px-2 py-0.5 text-xs font-mono",
        toneClasses[tone],
        className
      )}
      {...props}
    />
  );
}
