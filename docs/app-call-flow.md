
sequenceDiagram
    autonumber
    actor U as User
    participant FE as Frontend
    participant PW as ProjectWorkspace
    participant SP as SourcesPanel
    participant CP as ChatPanel
    participant SC as StudioContext
    participant API as Flask API
    participant AUTH as Auth and RBAC
    participant SS as SourceService
    participant TS as TaskService
    participant SPS as SourceProcessingService
    participant PDF as PDFService
    participant SBDB as Supabase DB
    participant SBST as Supabase Storage
    participant CLAUDE as Claude
    participant OAI as OpenAI Embeddings
    participant PINE as Pinecone
    participant MCS as MainChatService
    participant SEARCH as SourceSearchExecutor
    participant SIG as StudioSignalExecutor
    participant SA as Studio Audio Route
    participant AOS as AudioOverviewService
    participant TTS as ElevenLabs

    Note over FE,API: App load and auth gate
    FE->>API: GET /api/v1/auth/me
    API->>AUTH: resolve identity
    AUTH-->>API: auth_required, user info
    API-->>FE: auth status
    FE->>PW: render Dashboard or ProjectWorkspace

    Note over U,SBST: Phase 1 - Source upload and background processing
    U->>SP: upload PDF
    SP->>API: POST /projects/:projectId/sources
    API->>SS: upload_source(file)
    SS->>SBST: store raw PDF
    SS->>SBDB: insert source row status=uploaded
    SS->>TS: submit source_processing task
    SS->>SBDB: update source status=processing
    API-->>SP: source accepted

    loop while source is not ready
        SP->>API: GET /projects/:projectId/sources
        API->>SBDB: list source rows
        API-->>SP: statuses uploaded/processing/embedding/ready
    end

    TS->>SPS: process_source(projectId, sourceId)
    SPS->>SBST: download raw PDF
    SPS->>PDF: process as PDF
    PDF->>CLAUDE: extract text from page batches
    CLAUDE-->>PDF: extracted text per page
    PDF->>SBST: upload processed text
    PDF->>OAI: create embeddings for chunks
    OAI-->>PDF: vectors
    PDF->>PINE: upsert vectors using namespace=projectId
    PDF->>CLAUDE: generate summary
    PDF->>SBDB: update source status=ready with summary and embedding info

    Note over U,PINE: Phase 2 - Chat orchestration over ready sources
    U->>CP: ask question about the PDF
    CP->>API: POST /projects/:projectId/chats/:chatId/messages/stream
    API->>MCS: stream_message(...)
    MCS->>SBDB: store user message
    MCS->>SBDB: load chat, selected_source_ids, message history
    MCS->>MCS: build system prompt
    Note right of MCS: System prompt = base prompt<br/>+ source context<br/>+ memory context<br/>+ brand context
    MCS->>CLAUDE: send messages + tools
    Note right of MCS: Tools may include:<br/>memory<br/>studio_signal<br/>search_sources<br/>csv/database/freshdesk analyzers

    alt Claude decides retrieval is needed
        CLAUDE-->>MCS: tool_use search_sources
        MCS->>SEARCH: execute search_sources
        SEARCH->>SBST: load source chunks
        SEARCH->>PINE: semantic search if embedded
        SEARCH-->>MCS: relevant chunks
        MCS->>SBDB: store tool_result message
        MCS->>CLAUDE: continue tool loop with retrieved context
    end

    alt Claude decides Studio tools should be suggested
        CLAUDE-->>MCS: tool_use studio_signal
        MCS->>SIG: execute studio_signal
        SIG->>SBDB: insert rows into studio_signals table
        SIG-->>MCS: success
        MCS->>SBDB: store tool_result message
        MCS->>CLAUDE: continue tool loop
    end

    CLAUDE-->>MCS: final assistant answer
    MCS->>SBDB: store assistant message
    MCS-->>CP: stream deltas and final response

    CP->>API: GET /projects/:projectId/chats/:chatId
    API->>SBDB: fetch chat + studio_signals
    API-->>CP: chat with messages and studio_signals
    CP->>PW: onSignalsChange(studio_signals)
    PW->>SC: pass signals into StudioPanel
    Note over PW,SC: Studio buttons become active when signals exist for that item

    Note over U,TTS: Phase 3 - User clicks a Studio tool
    U->>SC: click Audio Overview
    SC->>SA: start generation for selected signal
    SA->>SBDB: create studio job row status=pending
    SA->>TS: submit audio_overview task
    SA-->>SC: job_id accepted

    loop poll until job completes
        SC->>SA: GET /studio/jobs/:jobId
        SA->>SBDB: read job status
        SA-->>SC: pending/processing/ready
    end

    TS->>AOS: generate_audio_overview(...)
    AOS->>SBST: read processed content or chunks
    AOS->>CLAUDE: generate audio script
    CLAUDE-->>AOS: narration script
    AOS->>TTS: convert script to speech
    TTS-->>AOS: mp3 audio
    AOS->>SBST: store audio and script
    AOS->>SBDB: update studio job status=ready with audio_url
    SC-->>U: audio player appears in Studio

