# Agentic Study Assistant — Phase 1 + Phase 2

A tool-calling study assistant built with **raw Pydantic schemas + xAI/OpenAI
function calling** — no LangChain, no LlamaIndex. Every piece of the agent
loop (schema generation, argument validation, tool dispatch, SSE streaming,
RAG retrieval, sandboxed code execution) is hand-written and readable end
to end.

## What's in Phase 2

- **RAG pipeline**: upload PDFs/Markdown notes, chunked and embedded into
  Qdrant with hybrid dense (BGE) + sparse (BM25) search, retrievable by
  the model via a `search_notes` tool.
- **Sandboxed code execution**: a `run_python_code` tool that runs
  LLM-authored Python in an isolated subprocess with CPU/memory/timeout
  limits.
- **Multi-session memory**: a server-side session store with a sidebar UI,
  plus token-budget-aware history trimming before each request hits Grok.

## Why no framework?

Orchestration frameworks are convenient, but they hide the exact mechanics
of tool calling and RAG behind abstractions. This project is built so you
can trace a request from "user types a question" all the way to "LLM
calls a tool, retrieves a chunk from Qdrant, or runs code" without
stepping through library internals. Start reading at
`backend/app/core/grok_client.py` — that's the heart of it.

## Project layout

```
backend/   FastAPI app, Pydantic schemas, tool implementations, Grok client,
           Qdrant RAG pipeline, code sandbox, session memory
frontend/  Next.js 14 App Router chat UI using @ai-sdk/react's useChat,
           document upload drawer, multi-session sidebar
```

## Prerequisites

- Python 3.11+
- Node.js 22+
- An xAI API key (https://console.x.ai)
- A Tavily API key (https://tavily.com) — optional; `web_search` falls
  back to DuckDuckGo scraping if omitted/invalid
- ~500MB free disk + internet access on first run, for FastEmbed to
  download the BGE and BM25 models from Hugging Face (cached locally
  after that — no per-request network calls to an embedding API)

## Backend setup

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# edit .env and fill in XAI_API_KEY and TAVILY_API_KEY

uvicorn app.main:app --reload --port 8000
```

Verify it's up: `curl http://localhost:8000/health` → `{"status":"ok"}`

The first document you upload (or the first `search_notes` tool call)
will trigger FastEmbed to download `BAAI/bge-small-en-v1.5` and the BM25
model from Hugging Face — this takes a minute and requires outbound
network access to `huggingface.co`. Subsequent runs use the local cache.

Qdrant runs embedded (local on-disk storage at `./qdrant_storage` by
default, no separate server to run) — see `QDRANT_STORAGE_PATH` in
`.env` to change it, or swap `QdrantClient(path=...)` for
`QdrantClient(url=...)` in `core/vector_db.py` to point at a real
Qdrant server/cluster instead.

## Frontend setup

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:3000. `NEXT_PUBLIC_API_URL` in `.env.local` already
points at `http://localhost:8000` — change it if your backend runs
elsewhere.

## How the agent loop actually works

1. Frontend's `useChat()` POSTs the conversation + a `session_id` to `/api/chat`.
2. `api/chat.py` converts AI SDK's `UIMessage[]` into plain
   `{role, content}` dicts, snapshots them into `core/memory.py`'s
   session store, trims the history to a token budget, and hands off
   to `stream_generator.py`.
3. `grok_client.run_agent_loop()` sends those messages to xAI along with
   the tool schemas from `registry.GET_ALL_XAI_TOOLS()` — now four tools:
   `calculator`, `web_search`, `search_notes`, `run_python_code`.
4. If Grok's response includes `tool_calls`, each call's raw JSON
   arguments are validated against the matching Pydantic model
   **before** anything executes — this is the safety boundary between
   "the model said to" and "we did it."
5. The validated tool runs (querying Qdrant, executing sandboxed Python,
   searching the web, or doing arithmetic), its result is appended back
   into the message history as a `role: "tool"` message, and the whole
   thing loops back to step 3 — capped at `MAX_TOOL_CALLS` (default 5).
6. Once Grok replies with plain text (no more tool calls), that text is
   the final answer, and `stream_generator.py` wraps every step of the
   above into Server-Sent Events matching the Vercel AI SDK's Data Stream
   Protocol, which `useChat()` on the frontend understands natively.

## How RAG retrieval works

1. `POST /api/documents/upload` accepts a PDF or Markdown file.
2. `core/document_parser.py` extracts text (page-by-page for PDFs via
   `pypdf`) and splits it into ~800-character overlapping chunks,
   preferring paragraph/sentence boundaries over mid-word cuts.
3. Each chunk is embedded twice — once as a dense vector (`BAAI/bge-small-en-v1.5`,
   384 dims, semantic similarity) and once as a sparse BM25 vector
   (lexical/keyword matching) — and upserted into a single Qdrant
   collection with both vector spaces plus a payload of
   `{filename, page_number, chunk_text}`.
4. When the model calls `search_notes`, `tools/notes_retrieval.py` embeds
   the query the same two ways and runs a hybrid query fused with
   Reciprocal Rank Fusion (RRF) — dense catches paraphrases, sparse
   catches exact terminology, RRF blends the two rankings.

## How the code sandbox works — and its real limitations

`tools/code_executor.py` runs Python in a **separate OS subprocess**
(not `eval()`), with `resource.setrlimit` capping CPU time (5s), memory
(512MB), max file size, and process count, plus a wall-clock timeout as
a backstop. Verified against real infinite-loop and memory-bomb scripts
during development — both get killed within the configured limits and
return structured stdout/stderr rather than hanging or crashing the
server.

**Read this before deploying anywhere multi-tenant or public:** this is
process-level sandboxing (rlimits + timeout), *not* a full security
sandbox. It does not use seccomp, Linux namespaces, or a container, so
it does not reliably block network access or filesystem access within
the executing user's own OS permissions. For a production, multi-tenant,
or public-internet deployment, wrap this in a real container/VM sandbox
(gVisor, Firecracker, Docker with a locked-down seccomp profile) before
trusting it with untrusted input. This limitation is intentional and
documented in the module itself — Phase 2 prioritizes a working,
understandable sandbox pattern over shipping a hardened one.

## Adding a new tool (e.g. a flashcard generator)

You only touch three files:

1. `schemas/tools.py` — add a Pydantic model with well-written
   `Field(description=...)` text (the LLM reads these).
2. `tools/your_tool.py` — write the function that does the work; return a
   dict, never raise.
3. `tools/registry.py` — add one entry to `_TOOL_DEFINITIONS`.

Nothing else needs to change — `schema_engine.py`, `grok_client.py`, and
the frontend's `tool-badge.tsx` all work generically off the registry
(add a case there only if you want a richer custom rendering than the
generic JSON-dump view, the way `code-preview.tsx` does for code
execution).

## Known Phase 2 limitations (by design, not oversight)

- **Session store is in-memory** — history is lost on server restart and
  doesn't share across multiple backend instances. Swap `MemoryStore` in
  `core/memory.py` for a Redis-backed implementation behind the same
  three methods (`set_messages`/`get_messages`/`list_sessions`) for
  production persistence.
- **The assistant's final reply isn't captured server-side until the
  *next* user turn** — the session store snapshots whatever the client
  sends on each request, and the client only includes the assistant's
  latest reply once it sends the following message. Fine for a sidebar
  preview; not a source of truth for the in-flight turn.
- **No OCR** — scanned PDFs with no embedded text layer will fail upload
  with a clear error rather than silently indexing nothing.
- **No auth** on `/api/chat`, `/api/documents/*`, or `/api/sessions/*` —
  add it before deploying anywhere public; anyone who can reach the
  backend can upload documents into everyone's shared knowledge base and
  read/delete any session.
- **Code sandbox is process-level, not container-level** — see the
  dedicated section above.
- `grok-2` is hardcoded as the default model in `config.py`; override via
  `XAI_MODEL` in `.env` if you want to point at a different Grok model.
