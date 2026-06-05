# AVPMAS — Architecture Diagram

**Autonomous Video Production & Multi-Agent System**  
Version 3.0 | LangGraph State Machine

---

## High-Level System Architecture

```mermaid
graph TB
    subgraph INPUT["INPUT LAYER"]
        UI[React Frontend<br/>localhost:5173]
        API[FastAPI Backend<br/>localhost:8000]
    end

    subgraph CEO["CEO AGENT (Router)"]
        CEONode[ceo_agent_node<br/>Mode Detection]
        CEONode -->|youtube_urls empty| AUTO[Autonomous Mode]
        CEONode -->|youtube_urls present| RES[Research Mode]
    end

    subgraph RESEARCH["RESEARCH DIVISION"]
        AUTO --> TI[Intelligence Division<br/>collect_trends]
        RES --> EXT[Multi-URL Extractor<br/>yt-dlp + Whisper]
        EXT --> SYN[Research Synthesizer<br/>LLM Pattern Extraction]
        TI --> TJ[Trend Judge]
        SYN --> RJ[Research Judge<br/>Confidence Scoring]
    end

    subgraph CREATIVE["CREATIVE DIVISION"]
        HOOKS[generate_hooks<br/>5 Variants]
        HJ[Hook Judge<br/>LLM Scoring]
        SCRIPTS[generate_scripts<br/>3 Variants]
        SJ[Script Judge<br/>LLM Scoring]
        THUMBS[generate_thumbnails<br/>5 Concepts]
        TJudge[Thumbnail Judge<br/>LLM Scoring]
        SCENES[generate_scene_breakdown<br/>Scene Generator]
    end

    subgraph ASSETS["ASSET GENERATION LAYER"]
        TTS[TTS Engine<br/>edge-tts → gTTS → Silent]
        IMGGEN[Image Generator<br/>local_sd → diffusers → pollinations → PIL]
        THUMB[Thumbnail Generator<br/>unique per-session path]
        BGM[BGM Fetcher<br/>yt-dlp / silent fallback]
    end

    subgraph ASSEMBLY["VIDEO ASSEMBLY LAYER"]
        FFMPEG[FFmpeg Pipeline<br/>Ken Burns + Subtitles]
        CONCAT[Scene Concatenator]
        BGMMIX[BGM Mixer]
        VALIDATE[Render Validator<br/>ffprobe]
        MP4[Final MP4]
    end

    subgraph MEMORY["MEMORY LAYER (ChromaDB)"]
        PERF[performance_memory]
        RESM[research_memory]
        CONTENT[content_memory]
        FAIL[failure_memory]
        SQLITE[SQLite Checkpoint Store]
    end

    UI --> API
    API --> CEO
    RJ --> HOOKS
    TJ --> HOOKS
    HOOKS --> HJ
    HJ --> SCRIPTS
    SCRIPTS --> SJ
    SJ --> THUMBS
    THUMBS --> TJudge
    TJudge --> SCENES
    SCENES --> TTS
    SCENES --> IMGGEN
    SCENES --> THUMB
    SCENES --> BGM
    TTS --> FFMPEG
    IMGGEN --> FFMPEG
    THUMB --> MP4
    FFMPEG --> CONCAT
    CONCAT --> BGMMIX
    BGMMIX --> VALIDATE
    VALIDATE --> MP4
    HJ --> PERF
    SJ --> PERF
    RJ --> RESM
    SQLITE -.->|HITL Checkpoint| API
```

---

## LangGraph State Machine — Node Execution Flow

```mermaid
stateDiagram-v2
    [*] --> ceo_routing
    ceo_routing --> multi_url_extractor : youtube_urls present
    ceo_routing --> collect_trends : no youtube_urls

    multi_url_extractor --> research_synthesizer
    research_synthesizer --> research_judge
    research_judge --> generate_hooks

    collect_trends --> trend_judge
    trend_judge --> generate_hooks

    generate_hooks --> hook_judge
    hook_judge --> generate_scripts
    generate_scripts --> script_judge
    script_judge --> generate_thumbnails
    generate_thumbnails --> thumbnail_judge
    thumbnail_judge --> generate_scene_breakdown
    generate_scene_breakdown --> [*] : HITL_PAUSED

    note right of generate_scene_breakdown
        Human-in-the-Loop checkpoint.
        Resume via POST /api/v1/video/resume
    end note
```

---

## Pipeline Status State Machine

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> EXTRACTING : CEO routes
    EXTRACTING --> SCRIPTING : Research complete
    SCRIPTING --> JUDGING : Scripts generated
    JUDGING --> HITL_PAUSED : Judges select winners
    HITL_PAUSED --> GENERATING_ASSETS : Human approves
    GENERATING_ASSETS --> ASSEMBLING : Assets ready
    ASSEMBLING --> PUBLISHING : FFmpeg complete
    PUBLISHING --> COMPLETED : Validation pass
    EXTRACTING --> FAILED : Error
    SCRIPTING --> FAILED : Error
    GENERATING_ASSETS --> FAILED : Error
    ASSEMBLING --> FAILED : Error
    FAILED --> RECOVERING : Retry triggered
    RECOVERING --> PENDING : Retry attempt
```

---

## Image Generation Priority Chain

```mermaid
flowchart TD
    A[Image Request] --> B{Port 7860 open?}
    B -->|Yes| C[Local Stable Diffusion<br/>A1111 / WebUI]
    C -->|Success| Z[Return image path]
    C -->|Fail| D[Diffusers Pipeline<br/>SD-Turbo GPU]
    B -->|No| D
    D -->|Success| Z
    D -->|Fail| E[Pollinations API<br/>Free cloud fallback]
    E -->|Success| Z
    E -->|Fail| F[PIL Synthetic Image<br/>Dark gradient + text overlay]
    F --> Z
```

---

## Memory Architecture

```mermaid
graph LR
    subgraph CHROMADB["ChromaDB PersistentClient"]
        PM[performance_memory<br/>Hook/Script scores]
        RM[research_memory<br/>Pattern abstractions]
        CM[content_memory<br/>Top hook text]
        FM[failure_memory<br/>Error classification]
        QM[quality_benchmarks]
    end
    subgraph SQLITE["SQLite (LangGraph)"]
        CP[checkpoints<br/>Full VideoState snapshots]
    end
    HJ[Hook Judge] --> PM
    SJ[Script Judge] --> PM
    RJ[Research Judge] --> RM
    CREATIVE[Creative Division] --> PM
    CREATIVE --> RM
    API[FastAPI] --> CP
```
