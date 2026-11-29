import React from "react";
import { cn } from "../../lib/utils";

const badgeVariants = {
  default: "border-transparent bg-primary text-primary-foreground shadow hover:bg-primary/80",
  secondary: "border-transparent bg-secondary text-secondary-foreground hover:bg-secondary/80",
  destructive: "border-transparent bg-destructive text-destructive-foreground shadow hover:bg-destructive/80",
  outline: "text-foreground border border-border",
  success: "border-transparent bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border border-emerald-500/30",
  warning: "border-transparent bg-amber-500/15 text-amber-700 dark:text-amber-300 border border-amber-500/30",
  purple: "border-transparent bg-purple-500/15 text-purple-700 dark:text-purple-300 border border-purple-500/30",
};

export function Badge({ className, variant = "default", ...props }) {
  return (
    <div
      className={cn(
        "inline-flex items-center rounded-md border px-2.5 py-0.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2",
        badgeVariants[variant],
        className
      )}
      {...props}
    />
  );
}
