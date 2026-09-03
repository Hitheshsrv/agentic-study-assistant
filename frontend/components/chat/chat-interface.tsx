"use client";

/**
 * NOTE on versions: `ai` and `@ai-sdk/react` are pinned to a matched v5
 * pair (see package.json). The AI SDK's SSE wire protocol changed in v6,
 * so client/server must agree on a major version or the stream silently
 * fails to parse — see FastAPI's `stream_generator.py` for the server side
 * of this same v5 protocol.
 */

import { useCallback, useEffect, useRef, useState } from "react";
import { useChat } from "@ai-sdk/react";
import { DefaultChatTransport } from "ai";
import { BookOpen, Paperclip } from "lucide-react";
import { ChatMessage } from "@/components/chat/chat-message";
import { MessageInput } from "@/components/chat/message-input";
import { Sidebar } from "@/components/chat/sidebar";
import { UploadDrawer } from "@/components/document/upload-drawer";
import type { IndexedDocument } from "@/components/document/document-list";
import { Button } from "@/components/ui/button";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const SUGGESTIONS = [
  "What's 18% of 240, and why would I use that in a tip calculation?",
  "Search for the current consensus on spaced repetition intervals.",
  "Explain the difference between mitosis and meiosis.",
  "Search my notes for how the professor defines opportunity cost.",
];

function createSessionId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  // Fallback for older browsers without crypto.randomUUID.
  return `session-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

interface StoredMessage {
  role: string;
  content: string;
}

interface RestoredMessage {
  id: string;
  role: "user" | "assistant";
  parts: { type: "text"; text: string }[];
}

/**
 * The actual chat pane, keyed by session id in the parent so switching
 * sessions cleanly remounts useChat() with that session's restored
 * history rather than trying to mutate an in-flight hook instance.
 */
function ChatPane({
  sessionId,
  initialMessages,
  onTurnComplete,
}: {
  sessionId: string;
  initialMessages: RestoredMessage[];
  onTurnComplete: () => void;
}) {
  const [input, setInput] = useState("");
  const scrollAnchorRef = useRef<HTMLDivElement>(null);
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const [autoScroll, setAutoScroll] = useState(true);

  const { messages, sendMessage, status, stop } = useChat({
    id: sessionId,
    messages: initialMessages,
    transport: new DefaultChatTransport({
      api: `${API_BASE_URL}/api/chat`,
      body: { session_id: sessionId },
    }),
    onFinish: onTurnComplete,
  });

  const isStreaming = status === "submitted" || status === "streaming";

  useEffect(() => {
    if (autoScroll) {
      scrollAnchorRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [messages, autoScroll]);

  const handleScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    setAutoScroll(distanceFromBottom < 120);
  };

  const handleSend = (text?: string) => {
    const value = (text ?? input).trim();
    if (!value) return;
    sendMessage({ text: value });
    setInput("");
    setAutoScroll(true);
  };

  return (
    <>
      <div ref={scrollContainerRef} onScroll={handleScroll} className="flex-1 overflow-y-auto px-4">
        <div className="mx-auto max-w-3xl">
          {messages.length === 0 ? (
            <div className="flex h-full min-h-[60vh] flex-col items-center justify-center gap-4 text-center">
              <p className="font-display text-lg text-ink-300">What are we studying today?</p>
              <div className="flex flex-col gap-2">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => handleSend(s)}
                    className="rounded-md border border-ink-700 bg-ink-900/50 px-3.5 py-2 text-left text-sm text-ink-300 transition-colors hover:border-signal/40 hover:text-ink-100"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((message) => (
              <ChatMessage
                key={message.id}
                role={message.role as "user" | "assistant" | "system"}
                parts={message.parts as never}
              />
            ))
          )}
          <div ref={scrollAnchorRef} />
        </div>
      </div>

      <MessageInput
        input={input}
        onInputChange={setInput}
        onSubmit={() => handleSend()}
        onStop={stop}
        isStreaming={isStreaming}
      />
    </>
  );
}

export default function ChatInterface() {
  const [sessionId, setSessionId] = useState<string>("");
  const [initialMessages, setInitialMessages] = useState<RestoredMessage[]>([]);
  const [sidebarRefreshKey, setSidebarRefreshKey] = useState(0);
  const [uploadDrawerOpen, setUploadDrawerOpen] = useState(false);
  const [documents, setDocuments] = useState<IndexedDocument[]>([]);

  // Mint a session id on first client render (avoids SSR/client mismatch
  // from calling crypto.randomUUID() during server rendering).
  useEffect(() => {
    if (!sessionId) {
      setSessionId(createSessionId());
    }
  }, [sessionId]);

  const fetchDocuments = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/documents`);
      if (!response.ok) return;
      const data: IndexedDocument[] = await response.json();
      setDocuments(data);
    } catch {
      // Non-fatal — the drawer just shows whatever it last had.
    }
  }, []);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const handleSelectSession = useCallback(async (id: string) => {
    try {
      const response = await fetch(`${API_BASE_URL}/api/sessions/${id}/messages`);
      const stored: StoredMessage[] = response.ok ? await response.json() : [];
      setInitialMessages(
        stored
          .filter((m) => m.role === "user" || m.role === "assistant")
          .map((m, idx) => ({
            id: `${id}-restored-${idx}`,
            role: m.role as "user" | "assistant",
            parts: [{ type: "text" as const, text: m.content }],
          }))
      );
    } catch {
      setInitialMessages([]);
    }
    setSessionId(id);
  }, []);

  const handleNewSession = useCallback(() => {
    setInitialMessages([]);
    setSessionId(createSessionId());
  }, []);

  const handleTurnComplete = useCallback(() => {
    setSidebarRefreshKey((k) => k + 1);
  }, []);

  if (!sessionId) {
    // Brief blank frame while the client mints a session id — avoids
    // rendering useChat() without a stable id and re-mounting instantly.
    return <div className="h-full w-full bg-ink-950" />;
  }

  return (
    <div className="flex h-full">
      <Sidebar
        activeSessionId={sessionId}
        onSelectSession={handleSelectSession}
        onNewSession={handleNewSession}
        refreshKey={sidebarRefreshKey}
      />

      <div className="flex h-full flex-1 flex-col">
        <header className="flex items-center justify-between gap-2.5 border-b border-ink-700 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-sm border border-signal/40 bg-signal/10 text-signal">
              <BookOpen size={16} />
            </div>
            <div>
              <h1 className="font-display text-[17px] leading-tight text-ink-100">
                Agentic Study Assistant
              </h1>
              <p className="text-xs text-ink-400">Notes RAG + calculator + web search + code sandbox</p>
            </div>
          </div>
          <Button variant="ghost" onClick={() => setUploadDrawerOpen(true)}>
            <Paperclip size={14} />
            Materials
            {documents.length > 0 && (
              <span className="ml-0.5 rounded-full bg-ink-700 px-1.5 py-0.5 text-[10px] text-ink-300">
                {documents.length}
              </span>
            )}
          </Button>
        </header>

        <ChatPane
          key={sessionId}
          sessionId={sessionId}
          initialMessages={initialMessages}
          onTurnComplete={handleTurnComplete}
        />
      </div>

      <UploadDrawer
        open={uploadDrawerOpen}
        onClose={() => setUploadDrawerOpen(false)}
        documents={documents}
        onDocumentsChanged={fetchDocuments}
      />
    </div>
  );
}
