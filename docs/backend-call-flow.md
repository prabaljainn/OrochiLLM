# NoobBook Backend Call Flow

This document shows the main Python execution paths for the backend.

Scope:
- Flask app bootstrap
- API blueprint registration
- Chat request path
- Source upload and processing path
- Studio async job path
- Background worker pool vs request path
- External services used on the hot path

Not shown in full detail:
- Every utility/helper file
- Frontend React flow
- Every provider-specific adapter internals

The mental model to keep in mind:

- Request lane: normal Flask request/response execution
- Background lane: `task_service` thread pool jobs
- Internal lane: per-job nested parallelism inside some services such as PDF extraction

## 1. Big Picture

```mermaid
flowchart TD
    A["start.py / WSGI boot"] --> B["backend/app/__init__.py<br/>create_app()"]
    B --> C["backend/app/api/__init__.py<br/>register api_bp + nested blueprints"]
    B --> D["CORS + SocketIO init"]
    B --> E["before_request auth checks"]

    C --> F["messages routes"]
    C --> G["sources routes"]
    C --> H["studio routes"]
    C --> I["auth/projects/chats/settings/etc."]

    subgraph RequestLane["Request Lane (normal Flask request handling)"]
        F --> J["backend/app/services/chat_services/main_chat_service.py"]
        G --> K["backend/app/services/source_services/source_service.py"]
        H --> L["studio route module<br/>e.g. audio.py / quizzes.py / wireframes.py"]
    end

    subgraph BackgroundLane["Background Lane (task_service ThreadPoolExecutor)"]
        M["backend/app/services/background_services/task_service.py<br/>MAX_WORKERS = 4"]
    end

    K --> M
    L --> M
    J --> M

    subgraph InternalLane["Internal Lane (nested concurrency inside a job)"]
        N["backend/app/services/ai_services/pdf_service.py<br/>batch-level ThreadPoolExecutor"]
    end

    M --> O["source_processing_service.process_source()"]
    O --> N

    J --> P["Supabase<br/>messages / chats / memory / studio_signal"]
    K --> Q["Supabase Storage<br/>raw / processed / chunks"]
    O --> R["Embedding service"]
    R --> S["Pinecone"]
    J --> T["Claude / LLM gateway"]
    N --> T
    L --> U["Feature-specific providers<br/>Claude / Imagen / ElevenLabs / etc."]
```

## 2. File-by-When-It-Executes

### App startup

- `backend/app/__init__.py`
- `backend/app/api/__init__.py`
- `backend/app/api/*/__init__.py` blueprints
- `backend/app/services/background_services/task_service.py`

What happens:
- Flask app is created
- CORS and SocketIO are initialized
- main API blueprint is registered
- nested blueprints are imported and registered
- `task_service = TaskService()` creates the background executor singleton

### On every chat request

- `backend/app/api/messages/routes.py`
- `backend/app/services/chat_services/main_chat_service.py`
- `backend/app/services/data_services/message_service.py`
- `backend/app/config/context_loader.py`
- `backend/app/config/prompt_loader.py`
- tool executors and integration services as needed

### On every source upload / source processing

- `backend/app/api/sources/routes.py`
- `backend/app/api/sources/uploads.py` for URL/text/research/database/MCP sources
- `backend/app/services/source_services/source_service.py`
- `backend/app/services/source_services/source_upload/*.py`
- `backend/app/services/source_services/source_processing/source_processing_service.py`
- type-specific processor such as `pdf_processor.py`
- AI helper such as `pdf_service.py`
- embedding + summary services

### On every studio job

- `backend/app/api/studio/*.py`
- `backend/app/services/background_services/task_service.py`
- feature-specific executor/service

## 3. Chat Execution Flow

```mermaid
sequenceDiagram
    participant U as User
    participant MR as api/messages/routes.py
    participant MCS as main_chat_service.py
    participant MSG as message_service.py
    participant CTX as context_loader.py
    participant LLM as Claude / gateway
    participant TOOL as tool executors
    participant SB as Supabase
    participant TS as task_service.py

    U->>MR: POST /projects/{project_id}/chats/{chat_id}/messages or /stream
    MR->>MCS: send_message(...) or stream_message(...)
    MCS->>SB: validate chat/project + store user message
    MCS->>CTX: build_full_context(...) + active sources + memory
    MCS->>MSG: build_api_messages(...)
    MCS->>LLM: send conversation + system prompt + tools

    alt LLM requests a tool
        LLM-->>MCS: tool call (search_sources / store_memory / studio signal / etc.)
        MCS->>TOOL: execute tool
        TOOL->>SB: optional reads/writes
        TOOL-->>MCS: tool result
        MCS->>LLM: continue tool loop
    end

    LLM-->>MCS: final answer text
    MCS->>SB: save assistant message + sync chat index

    opt first message in chat
        MCS->>TS: submit_task("chat_naming", ...)
        TS-->>SB: background_tasks status updates
    end

    MCS-->>MR: user_msg + assistant_msg
    MR-->>U: JSON response or SSE stream
```

Notes:
- Main chat answering is not part of the global `MAX_WORKERS = 4` pool.
- Streaming route starts a small local thread in `messages/routes.py` to keep SSE open while yielding events.
- The actual LLM work still belongs to the request-driven chat path, not the shared background task queue.

## 4. Source Upload and PDF Processing Flow

```mermaid
sequenceDiagram
    participant U as User
    participant SR as api/sources/routes.py or uploads.py
    participant SS as source_service.py
    participant SU as source_upload/file_upload.py or url_upload.py or text_upload.py
    participant SB as Supabase + Storage
    participant TS as task_service.py
    participant SPS as source_processing_service.py
    participant PP as pdf_processor.py
    participant PDF as pdf_service.py
    participant EMB as embedding_service.py
    participant PC as Pinecone
    participant LLM as Claude / gateway
    participant PROC as other processor module

    U->>SR: POST source upload / URL / text / research
    SR->>SS: upload_source(...) / add_url_source(...) / add_text_source(...)
    SS->>SU: delegate to specific upload module
    SU->>SB: upload raw file or metadata file to Storage
    SU->>SB: insert source row in sources table with status=uploaded
    SU->>TS: submit_task("source_processing", source_id, process_source, ...)
    SU->>SB: update source status=processing
    SU-->>SR: return quickly
    SR-->>U: source created

    TS->>SPS: worker thread runs process_source(project_id, source_id)
    SPS->>SB: download raw file to temp path
    SPS->>SPS: choose processor by extension

    alt PDF source
        SPS->>PP: process_pdf(...)
        PP->>PDF: extract_text_from_pdf(...)
        alt Anthropic credentials available
            PDF->>PDF: split pages into batches
            PDF->>PDF: run batch extraction in nested ThreadPoolExecutor
            PDF->>LLM: Claude page extraction calls
        else local fallback
            PDF->>PDF: pypdf text extraction
        end
        PDF->>SB: upload processed text file
        PP->>SB: set source status=embedding
        PP->>EMB: process_embeddings(...)
        EMB->>SB: upload chunks
        EMB->>PC: upsert vectors
        PP->>SB: save summary + mark source ready
    else Non-PDF source
        SPS->>PROC: text/docx/csv/image/audio/link/database/mcp/research processor
        PROC->>SB: upload processed text
        PROC->>EMB: chunk + embed if applicable
        PROC->>SB: ready/error status
    end
```

Notes:
- Request lane ends right after upload metadata is saved and task is queued.
- The long-running work continues in `task_service`.
- PDF processing may create another nested thread pool inside a single background job.

## 5. Studio Async Job Flow

```mermaid
sequenceDiagram
    participant U as User
    participant ST as api/studio/[feature].py
    participant SB as Supabase
    participant TS as task_service.py
    participant EX as feature executor/service
    participant AI as Claude / Imagen / ElevenLabs / other provider

    U->>ST: POST /projects/{id}/studio/[feature]
    ST->>SB: create job row with pending status
    ST->>TS: submit_task(feature_job, job_id, executor, ...)
    ST-->>U: return job_id immediately

    TS->>EX: worker thread executes feature job
    EX->>SB: update job running/progress
    EX->>AI: provider calls
    AI-->>EX: generated content/assets
    EX->>SB: save result metadata / files / status=ready

    U->>ST: GET job status
    ST->>SB: fetch job row
    ST-->>U: pending/running/ready/error
```

Examples:
- `audio.py`
- `quizzes.py`
- `flash_cards.py`
- `mind_maps.py`
- `flow_diagrams.py`
- `wireframes.py`
- `presentations.py`
- `business_reports.py`

## 6. Background Pool vs Request Path

```mermaid
flowchart LR
    A["Incoming request"] --> B{"Need immediate answer?"}
    B -- Yes --> C["Stay in request lane<br/>chat response, validation, CRUD"]
    B -- No / long-running --> D["Queue into task_service.submit_task(...)"]

    D --> E["ThreadPoolExecutor<br/>max_workers = 4"]
    E --> F["Background job runs"]

    F --> G{"Job has its own nested parallel work?"}
    G -- No --> H["Single background worker thread"]
    G -- Yes --> I["Job spawns its own internal concurrency<br/>example: pdf_service batch extraction"]
```

## 7. Where the Important Files Sit

| Execution moment | Main files |
|---|---|
| App bootstrap | `backend/app/__init__.py`, `backend/app/api/__init__.py` |
| Request auth / API registration | `backend/app/__init__.py`, `backend/app/api/__init__.py` |
| Chat request | `backend/app/api/messages/routes.py`, `backend/app/services/chat_services/main_chat_service.py` |
| Source CRUD | `backend/app/api/sources/routes.py`, `backend/app/services/source_services/source_service.py` |
| Alt source creation | `backend/app/api/sources/uploads.py`, `backend/app/services/source_services/source_upload/*.py` |
| Background task queue | `backend/app/services/background_services/task_service.py` |
| Source dispatcher | `backend/app/services/source_services/source_processing/source_processing_service.py` |
| PDF branch | `backend/app/services/source_services/source_processing/pdf_processor.py`, `backend/app/services/ai_services/pdf_service.py` |
| Embeddings / vector DB | `backend/app/services/ai_services/embedding_service.py`, `backend/app/services/integrations/pinecone/pinecone_service.py` |
| Studio jobs | `backend/app/api/studio/*.py`, `backend/app/services/tool_executors/*.py` |

## 8. Fast Reading Order

If you want to read the backend in the most useful order:

1. `backend/app/__init__.py`
2. `backend/app/api/__init__.py`
3. `backend/app/api/messages/routes.py`
4. `backend/app/services/chat_services/main_chat_service.py`
5. `backend/app/api/sources/routes.py`
6. `backend/app/api/sources/uploads.py`
7. `backend/app/services/source_services/source_service.py`
8. `backend/app/services/source_services/source_upload/file_upload.py`
9. `backend/app/services/background_services/task_service.py`
10. `backend/app/services/source_services/source_processing/source_processing_service.py`
11. `backend/app/services/source_services/source_processing/pdf_processor.py`
12. `backend/app/services/ai_services/pdf_service.py`

## 9. One-Line Summary

NoobBook backend is not a pure worker-only system.

It is a hybrid:
- Flask request path for live API/chat work
- `task_service` thread pool for async jobs
- nested per-job concurrency for selected heavy pipelines
