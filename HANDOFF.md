# Orochi-LM Lean Handoff

This package is sanitized for sharing.
No personal AI keys, custom gateway URLs, Supabase secrets, or preview-only env files are included.

## What The Recipient Needs
- Docker Desktop running
- Docker Compose v2
- Python 3 available on PATH
- Their own API credentials in `docker/.env`

## Quick Start (macOS / Linux / WSL)
```bash
cd Orochi-LM-lean-handoff
nano docker/.env
bash docker/setup.sh
```

## Quick Start (Windows PowerShell with Git Bash / WSL available)
```powershell
cd Orochi-LM-lean-handoff
notepad .\docker\.env
bash .\docker\setup.sh
```

## Minimum Required Env Values
```env
ANTHROPIC_API_KEY=<your-anthropic-api-key>
OPENAI_API_KEY=<your-openai-api-key>
PINECONE_API_KEY=<your-pinecone-api-key>
PINECONE_INDEX_NAME=<your-pinecone-index-name>
```

Optional custom gateway values:
```env
ANTHROPIC_BASE_URL=
OPENAI_BASE_URL=
ANTHROPIC_GATEWAY_HEADER_NAME=
ANTHROPIC_GATEWAY_HEADER_VALUE=
OPENAI_GATEWAY_HEADER_NAME=
OPENAI_GATEWAY_HEADER_VALUE=
```

## What The Setup Script Does
- Generates fresh Supabase secrets locally on their machine
- Creates the Docker network
- Starts self-hosted Supabase
- Builds backend and frontend images
- Starts the lean app

## Default URLs After Startup
- App: `http://localhost:8081`
- Backend: `http://localhost:5002`
- Supabase API: `http://localhost:8000`

## Important Note
The first run does build images locally. So the recipient does **not** need to build manually, but `bash docker/setup.sh` will perform the initial build for them.
