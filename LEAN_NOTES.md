# Lean Docker POC Notes

This worktree is the lean AWS POC variant. The original Desktop repo stays untouched.

## What was removed

- Supabase sidecars removed: `studio`, `realtime`, `imgproxy`, `meta`, `functions`, `analytics`, `vector`, `supavisor`, `minio`
- Kong routes removed for those sidecars so the gateway only fronts auth, REST, GraphQL, and storage
- Backend image removed:
  - LibreOffice
  - Playwright browser install + Linux browser libs
  - Node.js + `uv` runtime helpers
  - dev/test-only Python packages (`black`, `flake8`, `pytest`, `pytest-flask`)
  - optional observability package (`opik`)

## What still remains core

- Supabase DB
- Supabase Auth (`gotrue`)
- PostgREST
- Supabase Storage (file backend)
- Kong API gateway
- NoobBook backend, frontend, and migration job

## Expected behavior changes

- Presentation export/screenshot flows can fail because Chromium is no longer baked into the backend image
- PPTX-to-PDF conversion can fail because LibreOffice is no longer baked into the backend image
- MCP servers that depend on local `uvx`/`npx` subprocesses can fail because Node.js and `uv` were removed
- Supabase Studio/admin dashboard is no longer available on port `8000`; that port now serves API routes only
- Local Postgres pooler and MinIO console are no longer exposed

## Why this is still okay for the POC

The main app path still has the pieces needed for:

- frontend on port `80`
- backend on port `5001`
- Supabase auth/data/storage through Kong on port `8000`

This is not a true microservice architecture in the strict sense. It is one app plus a self-hosted Supabase bundle. The lean pass mainly removes bundled sidecars and heavy optional runtimes rather than splitting the system further.
