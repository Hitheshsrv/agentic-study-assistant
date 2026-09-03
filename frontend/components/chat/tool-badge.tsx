"use client";

import { Calculator, Globe, Loader2, CheckCircle2, XCircle, BookOpen, Code2 } from "lucide-react";
import { Accordion } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { CodePreview, type CodeExecutionResult } from "@/components/chat/code-preview";

/**
 * Shape of a tool part inside an AI SDK v5 UIMessage. The `state` field
 * progresses input-streaming -> input-available -> output-available (or
 * output-error), driven directly by the SSE parts our FastAPI backend
 * emits (tool-input-available / tool-output-available).
 */
export interface ToolPart {
  type: string; // e.g. "tool-calculator", "tool-web_search"
  toolCallId: string;
  state: "input-streaming" | "input-available" | "output-available" | "output-error";
  input?: Record<string, unknown>;
  output?: unknown;
  errorText?: string;
}

interface NotesSearchResultItem {
  filename: string;
  page_number: number | null;
  chunk_text: string;
  relevance_score: number;
}

const TOOL_META: Record<string, { label: string; icon: typeof Calculator }> = {
  calculator: { label: "Calculator", icon: Calculator },
  web_search: { label: "Web Search", icon: Globe },
  search_notes: { label: "Notes Search", icon: BookOpen },
  run_python_code: { label: "Python Sandbox", icon: Code2 },
};

function toolNameFromPartType(type: string): string {
  return type.replace(/^tool-/, "");
}

function StatusIcon({ state }: { state: ToolPart["state"] }) {
  if (state === "output-available") {
    return <CheckCircle2 size={13} className="text-signal" />;
  }
  if (state === "output-error") {
    return <XCircle size={13} className="text-red-400" />;
  }
  return <Loader2 size={13} className="animate-spin text-amber" />;
}

function statusLabel(toolLabel: string, state: ToolPart["state"]): string {
  switch (state) {
    case "input-streaming":
    case "input-available":
      return `Running ${toolLabel}\u2026`;
    case "output-available":
      return `${toolLabel} complete`;
    case "output-error":
      return `${toolLabel} failed`;
  }
}

function formatOutput(output: unknown): string {
  if (output && typeof output === "object" && "error" in (output as Record<string, unknown>)) {
    return String((output as Record<string, unknown>).error);
  }
  try {
    return JSON.stringify(output, null, 2);
  } catch {
    return String(output);
  }
}

function NotesSearchResults({ output }: { output: unknown }) {
  const results = (output as { results?: NotesSearchResultItem[]; note?: string; error?: string } | undefined);

  if (results?.error) {
    return <p className="text-xs text-red-400">{results.error}</p>;
  }
  if (results?.note) {
    return <p className="text-xs text-ink-500">{results.note}</p>;
  }
  if (!results?.results?.length) {
    return <p className="text-xs text-ink-500">No results.</p>;
  }

  return (
    <div className="space-y-2">
      {results.results.map((item, idx) => (
        <div key={idx} className="rounded-sm border border-ink-700 bg-ink-950/50 p-2">
          <div className="flex items-center justify-between gap-2 text-xs text-ink-400">
            <span className="truncate font-mono">
              {item.filename}
              {item.page_number != null ? ` · p.${item.page_number}` : ""}
            </span>
            <span className="shrink-0 font-mono text-ink-500">
              {(item.relevance_score * 100).toFixed(0)}% match
            </span>
          </div>
          <p className="mt-1 line-clamp-4 text-xs text-ink-300">{item.chunk_text}</p>
        </div>
      ))}
    </div>
  );
}

export function ToolBadge({ part }: { part: ToolPart }) {
  const toolName = toolNameFromPartType(part.type);
  const meta = TOOL_META[toolName] ?? { label: toolName, icon: Globe };
  const Icon = meta.icon;

  // The Python sandbox gets a dedicated rich preview (syntax-highlighted
  // source + stdout/stderr panes) instead of generic JSON dumping —
  // reading raw JSON for code output is unpleasant.
  if (toolName === "run_python_code" && part.input?.code) {
    const isRunning = part.state !== "output-available" && part.state !== "output-error";
    return (
      <Accordion
        className="mb-2 max-w-lg"
        defaultOpen
        trigger={
          <div className="flex items-center gap-2">
            <Icon size={13} className="shrink-0 text-ink-400" />
            <span className="truncate">{statusLabel(meta.label, part.state)}</span>
            <StatusIcon state={part.state} />
          </div>
        }
      >
        <CodePreview
          code={String(part.input.code)}
          result={part.output as CodeExecutionResult | undefined}
          isRunning={isRunning}
        />
      </Accordion>
    );
  }

  if (toolName === "search_notes") {
    return (
      <Accordion
        className="mb-2 max-w-lg"
        trigger={
          <div className="flex items-center gap-2">
            <Icon size={13} className="shrink-0 text-ink-400" />
            <span className="truncate">{statusLabel(meta.label, part.state)}</span>
            <StatusIcon state={part.state} />
          </div>
        }
      >
        {part.state === "output-available" ? (
          <NotesSearchResults output={part.output} />
        ) : part.state === "output-error" ? (
          <p className="text-xs text-red-400">{part.errorText}</p>
        ) : (
          <p className="text-xs text-ink-500">Searching your notes…</p>
        )}
      </Accordion>
    );
  }

  return (
    <Accordion
      className="mb-2 max-w-md"
      trigger={
        <div className="flex items-center gap-2">
          <Icon size={13} className="shrink-0 text-ink-400" />
          <span className="truncate">{statusLabel(meta.label, part.state)}</span>
          <StatusIcon state={part.state} />
        </div>
      }
    >
      <div className="space-y-2">
        {part.input && (
          <div>
            <Badge tone="neutral">input</Badge>
            <pre className="mt-1 overflow-x-auto rounded-sm bg-ink-950/60 p-2 font-mono text-xs text-ink-300">
              {JSON.stringify(part.input, null, 2)}
            </pre>
          </div>
        )}
        {part.state === "output-available" && (
          <div>
            <Badge tone={part.output && (part.output as Record<string, unknown>).error ? "error" : "success"}>
              output
            </Badge>
            <pre className="mt-1 overflow-x-auto rounded-sm bg-ink-950/60 p-2 font-mono text-xs text-ink-300">
              {formatOutput(part.output)}
            </pre>
          </div>
        )}
        {part.state === "output-error" && part.errorText && (
          <div>
            <Badge tone="error">error</Badge>
            <p className="mt-1 text-xs text-red-400">{part.errorText}</p>
          </div>
        )}
      </div>
    </Accordion>
  );
}
