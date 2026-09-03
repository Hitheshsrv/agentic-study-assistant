import { TextareaHTMLAttributes, forwardRef } from "react";
import clsx from "clsx";

type TextAreaProps = TextareaHTMLAttributes<HTMLTextAreaElement>;

export const TextArea = forwardRef<HTMLTextAreaElement, TextAreaProps>(
  ({ className, ...props }, ref) => {
    return (
      <textarea
        ref={ref}
        className={clsx(
          "w-full resize-none bg-transparent text-ink-100 placeholder:text-ink-500",
          "focus:outline-none",
          className
        )}
        {...props}
      />
    );
  }
);

TextArea.displayName = "TextArea";
