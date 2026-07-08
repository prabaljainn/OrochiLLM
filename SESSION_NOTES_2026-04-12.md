# Session Notes - 2026-04-12

This file captures the key technical decisions, findings, and operational notes from the working session on the NoobBook project.

## Scope Covered

- AI gateway wiring for Anthropic orchestration and OpenAI-compatible embeddings
- Pinecone configuration and index troubleshooting
- Source ingestion, summarization, embedding, and retrieval flow
- Studio activation behavior
- Background worker and scaling bottlenecks
- Local Docker runtime details
- Supabase and MinIO roles in the stack

## Architecture Summary

- Frontend: React app served on `http://localhost` (port `80`)
- Backend: Flask API on `http://localhost:5001`
- Supabase: local self-hosted stack on `http://localhost:8000`
- MinIO console: `http://localhost:9001`
- System of record: Supabase/Postgres
- Vector store: Pinecone
- LLM orchestration/generation: Anthropic-compatible gateway
- Embeddings: OpenAI-compatible embedding endpoint through company gateway

## LLM and Embeddings

- The app uses Anthropic-compatible chat for orchestration and response generation.
- Embeddings are a separate model path and can use a different base URI and API credentials than chat.
- That separation is expected and correct.
- Pinecone stores vectors only. It does not reconstruct original text from vectors.
- Original chunks remain in application storage and are looked up by chunk/source identifiers.

## Pinecone Findings and Fixes

### Root Cause

Pinecone was not working originally because of a combination of issues:

- hardcoded index handling in code
- environment confusion between index name and host URL
- dimension mismatch on the old index (`1024` vs app expectation `1536`)

### Code Changes Made

The following files were updated so the app respects the configured Pinecone index rather than a hardcoded value:

- [pinecone_service.py](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/backend/app/services/integrations/pinecone/pinecone_service.py)
- [pinecone_validator.py](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/backend/app/services/app_settings/validation/pinecone_validator.py)
- [api_keys.py](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/backend/app/api/settings/api_keys.py)

### Runtime Outcome

- Backend was rebuilt and restarted.
- Environment now resolves the configured Pinecone index correctly.
- The corrected Pinecone index uses dimension `1536` and metric `cosine`.
- At least one uploaded PDF source was confirmed as embedded successfully.

## Retrieval and Source Handling

- When a source is uploaded, the system extracts text, summarizes it, and stores source metadata.
- If embedding succeeds, chunks are embedded and sent to Pinecone.
- Retrieval uses the user query embedding to search Pinecone.
- Returned matches point back to stored chunks in the app data layer.
- The LLM receives source text/chunks as prompt context, not raw vectors.

## Chat Context Behavior

- Previous messages in the same conversation are part of the context chain.
- That means earlier user messages and model responses in the same chat can influence the next answer.
- This is separate from source retrieval context.

## Prompt Composition

The effective prompt is assembled from multiple layers:

- project prompt
- conversational history / memory context
- retrieved source context
- brand / behavior instructions

This means the final LLM request is not just the latest user message; it is a composed prompt with instructions plus relevant supporting context.

## Studio Behavior

- Studio activation is chat-signal driven, not merely source-driven.
- Studio options light up only when the model emits the `studio_signal` tool for the current chat.
- In the investigated case, the chat contained `search_sources` tool calls but no `studio_signal`.
- So the Studio panel not activating was due to missing model-emitted signal, not a simple frontend rendering bug.

## Active Task Counter Issue

- One Studio action can appear as `2` active tasks even when only one logical task was started.
- This appears to be a counting/aggregation issue in [active_tasks.py](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/backend/app/api/projects/active_tasks.py).
- Likely cause: one `studio_jobs` record plus one `background_tasks` record are both counted separately.
- This is a UI/backend accounting issue, not proof that two worker slots are actually consumed.

## Concurrency and Scaling Bottlenecks

### Current Limits

- Background task executor uses `ThreadPoolExecutor(max_workers=4)`.
- Gunicorn is configured with `workers = 1`.

### Implication

- The four background workers are shared by the backend instance, not reserved per user.
- On localhost, all of that contention is on the local machine.
- On a deployed server, the same limits apply per app instance/pod unless changed.

### Main Bottlenecks Identified

- single Gunicorn worker
- only four background task threads
- no durable queue/worker system for async jobs
- retry behavior exists but is inconsistent and not centralized
- mixed realtime patterns: polling, SSE, Socket.IO
- some legacy seams remain from migration from file-based state to Supabase-backed state

## Supabase and MinIO

- Supabase is running locally in Docker.
- Supabase/Postgres is where system data is stored.
- MinIO is present as an S3-compatible object store in the stack.
- In this local setup, Supabase Storage is configured with `STORAGE_BACKEND: file`.
- That means uploaded objects are currently stored on the local storage volume, not actively written into MinIO by default.
- MinIO is therefore not the active storage backend in the current configuration.

Reference:

- [docker-compose.yml](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/docker/supabase/docker-compose.yml)
- [supabase .env](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/docker/supabase/.env)

## Credentials and Secrets

Credentials were identified during the session for local Supabase and MinIO access, but they are not duplicated here.

Use:

- [docker/supabase/.env](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/docker/supabase/.env)

## Operational Notes

- Backend health endpoint responded successfully during validation.
- Frontend was accessible on port `80`.
- Supabase dashboard access required the configured basic-auth credentials.
- MinIO console is exposed separately and is not proof that Supabase Storage is using it.

## Recommended Next Cleanup Items

- fix active-task deduplication in [active_tasks.py](C:/Users/chirag.bhawnani/Desktop/Learnings/NoobBook/backend/app/api/projects/active_tasks.py)
- make Gunicorn worker count configurable by environment
- move background work to a proper queue/worker system if scaling beyond low traffic
- centralize retry/backoff policy
- unify realtime/update delivery strategy
- remove remaining local-file prompt loading assumptions where backend data already lives in Supabase
