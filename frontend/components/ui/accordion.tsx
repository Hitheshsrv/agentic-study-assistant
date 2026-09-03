"use client";

import { ReactNode, useState } from "react";
import { ChevronRight } from "lucide-react";
import clsx from "clsx";

interface AccordionProps {
  trigger: ReactNode;
  children: ReactNode;
  defaultOpen?: boolean;
  className?: string;
}

export function Accordion({ trigger, children, defaultOpen = false, className }: AccordionProps) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className={clsx("rounded-md border border-ink-700 bg-ink-900/40", className)}>
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm text-ink-300 hover:text-ink-100"
      >
        <ChevronRight
          size={14}
          className={clsx("shrink-0 transition-transform duration-150", open && "rotate-90")}
        />
        <div className="flex-1 min-w-0">{trigger}</div>
      </button>
      {open && (
        <div className="animate-rise border-t border-ink-700 px-3 py-2 text-sm text-ink-300">
          {children}
        </div>
      )}
    </div>
  );
}
