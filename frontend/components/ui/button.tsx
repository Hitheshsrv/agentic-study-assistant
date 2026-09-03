import { ButtonHTMLAttributes, forwardRef } from "react";
import clsx from "clsx";

type ButtonVariant = "primary" | "ghost" | "danger";

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    "bg-signal text-ink-950 hover:bg-signal/90 disabled:bg-ink-700 disabled:text-ink-400",
  ghost:
    "bg-transparent text-ink-300 hover:bg-ink-800 hover:text-ink-100 disabled:text-ink-600",
  danger:
    "bg-transparent text-ink-400 hover:text-red-400 hover:bg-red-500/10",
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", ...props }, ref) => {
    return (
      <button
        ref={ref}
        className={clsx(
          "inline-flex items-center justify-center gap-2 rounded-md px-3.5 py-2 text-sm font-medium",
          "transition-colors duration-150 disabled:cursor-not-allowed",
          variantClasses[variant],
          className
        )}
        {...props}
      />
    );
  }
);

Button.displayName = "Button";
