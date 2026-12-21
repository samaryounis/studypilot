import type { ButtonHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

const VARIANTS = {
  primary: "bg-brand-600 font-bold text-white hover:bg-brand-700 disabled:bg-brand-600/50",
  secondary:
    "border-2 border-stone-200 bg-white font-semibold text-ink hover:bg-stone-50 disabled:text-stone-400",
  ghost: "text-stone-600 hover:bg-stone-100 hover:text-stone-900",
} as const;

type Props = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: keyof typeof VARIANTS;
  size?: "sm" | "md";
};

type Style = { variant?: keyof typeof VARIANTS; size?: "sm" | "md"; className?: string };

/** Button classes, also used for links that should look like buttons. */
export function buttonStyles({ variant = "primary", size = "md", className }: Style = {}) {
  return cn(
    "inline-flex items-center justify-center gap-2 rounded-[14px] font-semibold transition-colors",
    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-500",
    "disabled:cursor-not-allowed",
    size === "sm" ? "h-9 px-3.5 text-sm" : "h-11 px-5 text-sm",
    VARIANTS[variant],
    className,
  );
}

export function Button({ variant, size, className, ...props }: Props) {
  return <button className={buttonStyles({ variant, size, className })} {...props} />;
}
