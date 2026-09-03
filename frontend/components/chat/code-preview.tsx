"use client";

import { Prism as SyntaxHighlighter } from "react-syntax-highlighter";
import { oneDark } from "react-syntax-highlighter/dist/esm/styles/prism";
import { Terminal, AlertTriangle, Clock } from "lucide-react";
import { Badge } from "@/components/ui/badge";

export interface CodeExecutionResult {
  stdout?: string;
  stderr?: string;
  exit_code?: number | null;
  timed_out?: boolean;
  error?: string;
}

interface CodePreviewProps {
  code: string;
  result?: CodeExecutionResult;
  /** True while the sandbox is still running — no result yet. */
  isRunning?: boolean;
}

/**
 * Renders a two-pane view of a sandboxed Python execution: the source
 * that ran, and what came back (stdout, stderr, exit status). Used inside
 * ToolBadge specifically for the `run_python_code` tool, since generic
 * JSON-dump formatting reads badly for code + console output.
 */
export function CodePreview({ code, result, isRunning }: CodePreviewProps) {
  const hasStderr = Boolean(result?.stderr?.trim());
  const hasStdout = Boolean(result?.stdout?.trim());
  const failed =
    !isRunning &&
    result &&
    (result.timed_out || result.error || (result.exit_code !== undefined && result.exit_code !== 0));

  return (
    <div className="space-y-2">
      <div>
        <Badge tone="neutral">python</Badge>
        <div className="mt-1 overflow-x-auto rounded-sm border border-ink-700">
          <SyntaxHighlighter
            language="python"
            style={oneDark}
            customStyle={{ margin: 0, padding: "10px 12px", background: "#12161f", fontSize: "12.5px" }}
          >
            {code}
          </SyntaxHighlighter>
        </div>
      </div>

      {isRunning && (
        <p className="flex items-center gap-1.5 text-xs text-amber">
          <Clock size={12} className="animate-pulse" />
          Executing in sandbox (5s CPU limit, 512MB memory limit, no network)…
        </p>
      )}

      {!isRunning && result?.timed_out && (
        <p className="flex items-center gap-1.5 text-xs text-red-400">
          <AlertTriangle size={12} />
          Killed — exceeded the sandbox's execution time limit.
        </p>
      )}

      {!isRunning && hasStdout && (
        <div>
          <Badge tone="success">
            <Terminal size={11} />
            stdout
          </Badge>
          <pre className="mt-1 max-h-64 overflow-auto rounded-sm bg-ink-950/60 p-2 font-mono text-xs text-ink-200 whitespace-pre-wrap">
            {result!.stdout}
          </pre>
        </div>
      )}

      {!isRunning && hasStderr && (
        <div>
          <Badge tone="error">
            <Terminal size={11} />
            stderr
          </Badge>
          <pre className="mt-1 max-h-64 overflow-auto rounded-sm bg-ink-950/60 p-2 font-mono text-xs text-red-300 whitespace-pre-wrap">
            {result!.stderr}
          </pre>
        </div>
      )}

      {!isRunning && !hasStdout && !hasStderr && !failed && (
        <p className="text-xs text-ink-500">Script ran with no output.</p>
      )}

      {!isRunning && result?.exit_code !== undefined && result?.exit_code !== null && (
        <p className="text-xs text-ink-500">
          Exit code: <span className="font-mono">{result.exit_code}</span>
        </p>
      )}
    </div>
  );
}
