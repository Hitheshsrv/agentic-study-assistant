"use client";

import { useCallback, useRef, useState } from "react";
import { UploadCloud, FileText, X, Loader2, CheckCircle2, AlertCircle } from "lucide-react";
import clsx from "clsx";
import { Button } from "@/components/ui/button";
import { DocumentList, type IndexedDocument } from "@/components/document/document-list";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const ACCEPTED_EXTENSIONS = [".pdf", ".md", ".markdown"];
const MAX_FILE_SIZE_MB = 25;

interface UploadTask {
  id: string;
  filename: string;
  status: "uploading" | "success" | "error";
  message?: string;
}

interface UploadDrawerProps {
  open: boolean;
  onClose: () => void;
  documents: IndexedDocument[];
  onDocumentsChanged: () => void;
}

function isAcceptedFile(file: File): boolean {
  const lower = file.name.toLowerCase();
  return ACCEPTED_EXTENSIONS.some((ext) => lower.endsWith(ext));
}

export function UploadDrawer({ open, onClose, documents, onDocumentsChanged }: UploadDrawerProps) {
  const [isDragging, setIsDragging] = useState(false);
  const [tasks, setTasks] = useState<UploadTask[]>([]);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const uploadFile = useCallback(
    async (file: File) => {
      const taskId = `${file.name}-${Date.now()}`;

      if (!isAcceptedFile(file)) {
        setTasks((prev) => [
          ...prev,
          { id: taskId, filename: file.name, status: "error", message: "Only .pdf and .md files are supported." },
        ]);
        return;
      }

      if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
        setTasks((prev) => [
          ...prev,
          { id: taskId, filename: file.name, status: "error", message: `File exceeds ${MAX_FILE_SIZE_MB}MB limit.` },
        ]);
        return;
      }

      setTasks((prev) => [...prev, { id: taskId, filename: file.name, status: "uploading" }]);

      try {
        const formData = new FormData();
        formData.append("file", file);

        const response = await fetch(`${API_BASE_URL}/api/documents/upload`, {
          method: "POST",
          body: formData,
        });

        if (!response.ok) {
          const body = await response.json().catch(() => ({ detail: "Upload failed." }));
          throw new Error(body.detail ?? `Upload failed (${response.status}).`);
        }

        const data = await response.json();
        setTasks((prev) =>
          prev.map((t) =>
            t.id === taskId
              ? { ...t, status: "success", message: `${data.chunks_indexed} chunks indexed` }
              : t
          )
        );
        onDocumentsChanged();
      } catch (err) {
        const message = err instanceof Error ? err.message : "Unknown upload error.";
        setTasks((prev) => prev.map((t) => (t.id === taskId ? { ...t, status: "error", message } : t)));
      }
    },
    [onDocumentsChanged]
  );

  const handleFiles = useCallback(
    (fileList: FileList | null) => {
      if (!fileList) return;
      Array.from(fileList).forEach((file) => uploadFile(file));
    },
    [uploadFile]
  );

  const handleDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragging(false);
    handleFiles(e.dataTransfer.files);
  };

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/40" onClick={onClose}>
      <div
        className="flex h-full w-full max-w-sm flex-col border-l border-ink-700 bg-ink-950 shadow-2xl animate-rise"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-ink-700 px-4 py-3.5">
          <h2 className="font-display text-base text-ink-100">Study Materials</h2>
          <button
            onClick={onClose}
            aria-label="Close upload drawer"
            className="rounded-sm p-1 text-ink-400 hover:bg-ink-800 hover:text-ink-100"
          >
            <X size={16} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragging(true);
            }}
            onDragLeave={() => setIsDragging(false)}
            onDrop={handleDrop}
            className={clsx(
              "flex flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed px-4 py-8 text-center transition-colors",
              isDragging ? "border-signal bg-signal/5" : "border-ink-700 bg-ink-900/40"
            )}
          >
            <UploadCloud size={22} className={isDragging ? "text-signal" : "text-ink-500"} />
            <p className="text-sm text-ink-300">Drag a PDF or Markdown file here</p>
            <p className="text-xs text-ink-500">or</p>
            <Button variant="ghost" onClick={() => fileInputRef.current?.click()}>
              Browse files
            </Button>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.md,.markdown"
              multiple
              className="hidden"
              onChange={(e) => handleFiles(e.target.files)}
            />
            <p className="mt-1 text-xs text-ink-600">PDF or Markdown &middot; up to {MAX_FILE_SIZE_MB}MB</p>
          </div>

          {tasks.length > 0 && (
            <div className="mt-4 space-y-1.5">
              {tasks.map((task) => (
                <div
                  key={task.id}
                  className="flex items-center gap-2 rounded-sm border border-ink-700 bg-ink-900/40 px-2.5 py-2 text-xs"
                >
                  {task.status === "uploading" && <Loader2 size={13} className="animate-spin text-amber shrink-0" />}
                  {task.status === "success" && <CheckCircle2 size={13} className="text-signal shrink-0" />}
                  {task.status === "error" && <AlertCircle size={13} className="text-red-400 shrink-0" />}
                  <FileText size={13} className="shrink-0 text-ink-500" />
                  <span className="truncate text-ink-200">{task.filename}</span>
                  {task.message && (
                    <span
                      className={clsx(
                        "ml-auto shrink-0 truncate",
                        task.status === "error" ? "text-red-400" : "text-ink-500"
                      )}
                    >
                      {task.message}
                    </span>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="mt-6">
            <h3 className="mb-2 text-xs font-medium uppercase tracking-wide text-ink-500">
              Indexed documents
            </h3>
            <DocumentList documents={documents} onDeleted={onDocumentsChanged} />
          </div>
        </div>
      </div>
    </div>
  );
}
