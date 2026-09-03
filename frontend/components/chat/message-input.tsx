"use client";

import { FormEvent, KeyboardEvent, useEffect, useRef } from "react";
import { ArrowUp, Square } from "lucide-react";
import { TextArea } from "@/components/ui/input";
import { Button } from "@/components/ui/button";

interface MessageInputProps {
  input: string;
  onInputChange: (value: string) => void;
  onSubmit: () => void;
  onStop: () => void;
  isStreaming: boolean;
}

const MAX_TEXTAREA_HEIGHT_PX = 200;

export function MessageInput({
  input,
  onInputChange,
  onSubmit,
  onStop,
  isStreaming,
}: MessageInputProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Auto-grow the textarea up to a cap, then let it scroll internally.
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT_PX)}px`;
  }, [input]);

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      if (input.trim() && !isStreaming) {
        onSubmit();
      }
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (input.trim() && !isStreaming) {
      onSubmit();
    }
  };

  return (
    <div className="sticky bottom-0 border-t border-ink-700 bg-ink-950/95 px-4 pb-4 pt-3 backdrop-blur-sm">
      <form
        onSubmit={handleSubmit}
        className="mx-auto flex max-w-3xl items-end gap-2 rounded-lg border border-ink-700 bg-ink-900 px-3 py-2.5 focus-within:border-signal/50"
      >
        <TextArea
          ref={textareaRef}
          value={input}
          onChange={(e) => onInputChange(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask a question, or give me something to calculate or look up…"
          rows={1}
          className="max-h-[200px] text-[15px]"
          aria-label="Message"
        />
        {isStreaming ? (
          <Button type="button" variant="danger" onClick={onStop} aria-label="Stop generating">
            <Square size={15} />
          </Button>
        ) : (
          <Button type="submit" disabled={!input.trim()} aria-label="Send message">
            <ArrowUp size={16} />
          </Button>
        )}
      </form>
      <p className="mx-auto mt-1.5 max-w-3xl text-center text-xs text-ink-500">
        Enter to send &middot; Shift+Enter for a new line
      </p>
    </div>
  );
}
