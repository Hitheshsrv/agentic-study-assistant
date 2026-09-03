"use client";

import ReactMarkdown from "react-markdown";
import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import { GraduationCap, User } from "lucide-react";
import clsx from "clsx";
import { ToolBadge, type ToolPart } from "@/components/chat/tool-badge";

/**
 * Loosely-typed UIMessage part shape — kept intentionally minimal for
 * Phase 1 rather than importing the full AI SDK message type, since we
 * only render text and tool-call parts here.
 */
interface MessagePart {
  type: string;
  text?: string;
  [key: string]: unknown;
}

export interface ChatMessageProps {
  role: "user" | "assistant" | "system";
  parts: MessagePart[];
}

function CodeBlock({ className, children }: { className?: string; children?: React.ReactNode }) {
  const match = /language-(\w+)/.exec(className || "");
  const language = match?.[1];

  if (!language) {
    return <code className={className}>{children}</code>;
  }

  return (
    <SyntaxHighlighter
      style={oneDark}
      language={language}
      PreTag="div"
      customStyle={{ margin: 0, background: "transparent", padding: 0 }}
    >
      {String(children).replace(/\n$/, "")}
    </SyntaxHighlighter>
  );
}

export function ChatMessage({ role, parts }: ChatMessageProps) {
  const isUser = role === "user";

  return (
    <div className={clsx("flex gap-3 py-3", isUser && "flex-row-reverse")}>
      <div
        className={clsx(
          "flex h-7 w-7 shrink-0 items-center justify-center rounded-sm border",
          isUser ? "border-ink-600 bg-ink-800 text-ink-300" : "border-signal/40 bg-signal/10 text-signal"
        )}
      >
        {isUser ? <User size={14} /> : <GraduationCap size={14} />}
      </div>

      <div className={clsx("max-w-[75%] space-y-1", isUser && "flex flex-col items-end")}>
        {parts.map((part, idx) => {
          if (part.type === "text") {
            return (
              <div
                key={idx}
                className={clsx(
                  "rounded-lg px-3.5 py-2.5 text-[15px]",
                  isUser
                    ? "bg-ink-800 text-ink-100"
                    : "prose-study bg-ink-900/60 border border-ink-700 text-ink-100"
                )}
              >
                <ReactMarkdown
                  components={{
                    code: ({ className, children }) => (
                      <CodeBlock className={className}>{children}</CodeBlock>
                    ),
                  }}
                >
                  {part.text || ""}
                </ReactMarkdown>
              </div>
            );
          }

          if (part.type.startsWith("tool-")) {
            return <ToolBadge key={idx} part={part as unknown as ToolPart} />;
          }

          return null;
        })}
      </div>
    </div>
  );
}
