"use client";

import { useState } from "react";
import { FileText, Trash2, Loader2 } from "lucide-react";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface IndexedDocument {
  filename: string;
  chunk_count: number;
}

interface DocumentListProps {
  documents: IndexedDocument[];
  onDeleted: () => void;
}

export function DocumentList({ documents, onDeleted }: DocumentListProps) {
  const [deletingFilename, setDeletingFilename] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleDelete = async (filename: string) => {
    setDeletingFilename(filename);
    setError(null);
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/documents/${encodeURIComponent(filename)}`,
        { method: "DELETE" }
      );
      if (!response.ok) {
        throw new Error(`Failed to delete (${response.status}).`);
      }
      onDeleted();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete document.");
    } finally {
      setDeletingFilename(null);
    }
  };

  if (documents.length === 0) {
    return <p className="text-xs text-ink-500">No documents indexed yet.</p>;
  }

  return (
    <div className="space-y-1.5">
      {error && <p className="text-xs text-red-400">{error}</p>}
      {documents.map((doc) => {
        const isDeleting = deletingFilename === doc.filename;
        return (
          <div
            key={doc.filename}
            className="flex items-center gap-2 rounded-sm border border-ink-700 bg-ink-900/40 px-2.5 py-2 text-xs"
          >
            <FileText size={13} className="shrink-0 text-ink-500" />
            <span className="min-w-0 flex-1 truncate text-ink-200">{doc.filename}</span>
            <span className="shrink-0 font-mono text-ink-500">{doc.chunk_count} chunks</span>
            <button
              onClick={() => handleDelete(doc.filename)}
              disabled={isDeleting}
              aria-label={`Delete ${doc.filename}`}
              className="shrink-0 rounded-sm p-1 text-ink-500 hover:bg-red-500/10 hover:text-red-400 disabled:opacity-50"
            >
              {isDeleting ? <Loader2 size={13} className="animate-spin" /> : <Trash2 size={13} />}
            </button>
          </div>
        );
      })}
    </div>
  );
}
