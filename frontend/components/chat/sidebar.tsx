"use client";

import { useEffect, useState } from "react";
import { MessageSquarePlus, Trash2, PanelLeftClose, PanelLeftOpen, Loader2 } from "lucide-react";
import clsx from "clsx";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface SessionSummary {
  session_id: string;
  message_count: number;
  updated_at: number;
  preview: string;
}

interface SidebarProps {
  activeSessionId: string;
  onSelectSession: (sessionId: string) => void;
  onNewSession: () => void;
  /** Bumped by the parent whenever a chat turn completes, to trigger a refetch. */
  refreshKey: number;
}

function formatRelativeTime(unixSeconds: number): string {
  const deltaMs = Date.now() - unixSeconds * 1000;
  const minutes = Math.floor(deltaMs / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

export function Sidebar({ activeSessionId, onSelectSession, onNewSession, refreshKey }: SidebarProps) {
  const [collapsed, setCollapsed] = useState(false);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const fetchSessions = async () => {
      try {
        const response = await fetch(`${API_BASE_URL}/api/sessions`);
        if (!response.ok) throw new Error(`Failed to load sessions (${response.status}).`);
        const data: SessionSummary[] = await response.json();
        if (!cancelled) {
          setSessions(data);
          setError(null);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Failed to load sessions.");
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    fetchSessions();
    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  const handleDelete = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await fetch(`${API_BASE_URL}/api/sessions/${sessionId}`, { method: "DELETE" });
      setSessions((prev) => prev.filter((s) => s.session_id !== sessionId));
      if (sessionId === activeSessionId) {
        onNewSession();
      }
    } catch {
      setError("Failed to delete session.");
    }
  };

  if (collapsed) {
    return (
      <div className="flex h-full w-12 flex-col items-center border-r border-ink-700 bg-ink-950 py-3">
        <button
          onClick={() => setCollapsed(false)}
          aria-label="Expand sidebar"
          className="rounded-sm p-1.5 text-ink-400 hover:bg-ink-800 hover:text-ink-100"
        >
          <PanelLeftOpen size={16} />
        </button>
      </div>
    );
  }

  return (
    <div className="flex h-full w-64 shrink-0 flex-col border-r border-ink-700 bg-ink-950">
      <div className="flex items-center justify-between border-b border-ink-700 px-3 py-3">
        <span className="text-xs font-medium uppercase tracking-wide text-ink-500">Sessions</span>
        <button
          onClick={() => setCollapsed(true)}
          aria-label="Collapse sidebar"
          className="rounded-sm p-1 text-ink-400 hover:bg-ink-800 hover:text-ink-100"
        >
          <PanelLeftClose size={15} />
        </button>
      </div>

      <div className="px-3 pt-3">
        <button
          onClick={onNewSession}
          className="flex w-full items-center gap-2 rounded-md border border-ink-700 px-3 py-2 text-sm text-ink-300 hover:border-signal/40 hover:text-ink-100"
        >
          <MessageSquarePlus size={15} />
          New session
        </button>
      </div>

      <div className="flex-1 overflow-y-auto px-2 py-3">
        {isLoading && (
          <div className="flex justify-center py-4">
            <Loader2 size={16} className="animate-spin text-ink-500" />
          </div>
        )}
        {error && <p className="px-2 text-xs text-red-400">{error}</p>}
        {!isLoading && sessions.length === 0 && (
          <p className="px-2 text-xs text-ink-500">No past sessions yet.</p>
        )}
        <div className="space-y-1">
          {sessions.map((session) => (
            <button
              key={session.session_id}
              onClick={() => onSelectSession(session.session_id)}
              className={clsx(
                "group flex w-full items-start gap-2 rounded-md px-2.5 py-2 text-left text-sm transition-colors",
                session.session_id === activeSessionId
                  ? "bg-signal/10 text-ink-100"
                  : "text-ink-400 hover:bg-ink-800 hover:text-ink-200"
              )}
            >
              <div className="min-w-0 flex-1">
                <p className="truncate">{session.preview}</p>
                <p className="mt-0.5 text-xs text-ink-500">
                  {session.message_count} msgs &middot; {formatRelativeTime(session.updated_at)}
                </p>
              </div>
              <span
                role="button"
                tabIndex={0}
                onClick={(e) => handleDelete(session.session_id, e)}
                aria-label="Delete session"
                className="shrink-0 rounded-sm p-1 text-ink-600 opacity-0 hover:bg-red-500/10 hover:text-red-400 group-hover:opacity-100"
              >
                <Trash2 size={13} />
              </span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
