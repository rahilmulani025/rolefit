import { forwardRef, useId, type TextareaHTMLAttributes } from "react";
import { cn } from "@/lib/cn";

export type TextareaProps = TextareaHTMLAttributes<HTMLTextAreaElement> & {
  label?: string;
  hint?: string;
  error?: string;
  characterCount?: number;
  maxCharacters?: number;
};

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(
  (
    {
      label,
      hint,
      error,
      characterCount,
      maxCharacters,
      id,
      className,
      required,
      rows = 5,
      ...props
    },
    ref,
  ) => {
    const generatedId = useId();
    const textareaId = id ?? generatedId;
    const hintId = hint ? `${textareaId}-hint` : undefined;
    const errorId = error ? `${textareaId}-error` : undefined;
    const describedBy = [errorId, hintId].filter(Boolean).join(" ") || undefined;

    return (
      <div className="flex flex-col gap-1.5">
        {label && (
          <div className="flex items-baseline justify-between gap-2">
            <label htmlFor={textareaId} className="text-sm font-medium text-ink">
              {label}
              {required && (
                <span className="ml-1 text-danger" aria-hidden="true">
                  *
                </span>
              )}
            </label>
            {typeof characterCount === "number" && (
              <span className="text-xs text-muted">
                {characterCount.toLocaleString()}
                {typeof maxCharacters === "number" ? ` / ${maxCharacters.toLocaleString()}` : ""} chars
              </span>
            )}
          </div>
        )}
        <textarea
          ref={ref}
          id={textareaId}
          rows={rows}
          required={required}
          aria-invalid={error ? true : undefined}
          aria-describedby={describedBy}
          className={cn(
            "w-full rounded-lg border bg-surface px-3.5 py-2.5 text-sm leading-relaxed text-ink placeholder:text-muted/70 transition-colors",
            "focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-navy",
            "disabled:cursor-not-allowed disabled:bg-surface-subtle disabled:text-muted",
            error ? "border-danger" : "border-line-strong hover:border-muted/60",
            className,
          )}
          {...props}
        />
        {hint && !error && (
          <p id={hintId} className="text-xs text-muted">
            {hint}
          </p>
        )}
        {error && (
          <p id={errorId} role="alert" className="text-xs font-medium text-danger">
            {error}
          </p>
        )}
      </div>
    );
  },
);

Textarea.displayName = "Textarea";
