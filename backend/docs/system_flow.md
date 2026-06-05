# AVPMAS — System Flow

**End-to-End Request Lifecycle**

---

## Complete Sequence Diagram

```mermaid
sequenceDiagram
    actor User
    participant FE as React Frontend
    participant API as FastAPI (main.py)
    participant CEO as CEO Agent
    participant RES as Research Division
    participant CREATIVE as Creative Division
    participant JUDGES as Judge Layer
    participant SCENE as Scene Generator
    participant ASSETS as Asset Generator
    participant ASSEMBLE as Video Assembler
    participant MEMORY as ChromaDB Memory

    User->>FE: Enter topic / URLs + style + duration
    FE->>API: POST /api/v1/video/start
    API->>CEO: invoke graph (new_state)
    
    alt Autonomous Mode (no URLs)
        CEO->>RES: collect_trends()
        RES->>RES: LLM generates topic synopsis
        RES->>JUDGES: trend_judge_node()
        JUDGES->>JUDGES: Score topic opportunities
    else Research Mode (URLs provided)
        CEO->>RES: multi_url_extractor_node()
        RES->>RES: yt-dlp download + Whisper transcription
        RES->>RES: research_synthesizer_node() — pattern extraction
        RES->>JUDGES: research_judge_node()
        JUDGES->>JUDGES: Confidence scoring (transcript × source × pattern)
    end

    JUDGES->>CREATIVE: generate_hooks() — 5 variants
    MEMORY-->>CREATIVE: Retrieve past performance patterns
    MEMORY-->>CREATIVE: Retrieve research memory patterns
    CREATIVE->>JUDGES: hook_judge_node()
    JUDGES->>JUDGES: LLM scores each hook (virality, retention)
    JUDGES->>MEMORY: Store scores in performance_memory
    JUDGES->>CREATIVE: selected_hook → generate_scripts()

    CREATIVE->>CREATIVE: generate_scripts() — 3 variants
    CREATIVE->>JUDGES: script_judge_node()
    JUDGES->>JUDGES: LLM scores pacing, retention, narrative
    JUDGES->>MEMORY: Store scores in performance_memory
    JUDGES->>CREATIVE: selected_script → generate_thumbnails()

    CREATIVE->>CREATIVE: generate_thumbnails() — 5 concepts
    CREATIVE->>JUDGES: thumbnail_judge_node()
    JUDGES->>JUDGES: LLM scores CTR potential, visual impact
    JUDGES->>SCENE: selected_thumbnail → generate_scene_breakdown()

    SCENE->>SCENE: Attempt 1: LLM JSON mode (strict prompt)
    alt LLM JSON valid
        SCENE->>SCENE: Pydantic validation (SceneListModel)
    else JSON malformed
        SCENE->>SCENE: json_repair() → re-validate
    else All 3 attempts fail
        SCENE->>SCENE: Scene Splitter Fallback (deterministic)
    end

    API-->>FE: HITL_PAUSED (checkpoint saved)
    FE-->>User: Show script for review

    User->>FE: Approve / Edit script
    FE->>API: POST /api/v1/video/resume
    API->>ASSETS: asset_generator_node()

    ASSETS->>ASSETS: batch_generate_audio() — edge-tts → gTTS → silent
    ASSETS->>ASSETS: batch_generate_images() — local_sd → diffusers → pollinations → PIL
    ASSETS->>ASSETS: generate_thumbnail() — unique path per session_id
    ASSETS->>ASSETS: fetch_bgm() — yt-dlp → silent fallback

    ASSETS->>ASSEMBLE: assembly_editor_node()
    loop Per Scene
        ASSEMBLE->>ASSEMBLE: Validate image path (fallback if missing)
        ASSEMBLE->>ASSEMBLE: Validate audio path (silent fallback if missing)
        ASSEMBLE->>ASSEMBLE: Generate SRT subtitle file
        ASSEMBLE->>ASSEMBLE: ffmpeg: image + audio + Ken Burns zoom + subtitles → scene_N.mp4
    end
    ASSEMBLE->>ASSEMBLE: ffmpeg concat all scene_N.mp4 → combined.mp4
    ASSEMBLE->>ASSEMBLE: ffmpeg mix BGM at 10% volume → video_{session_id}.mp4
    ASSEMBLE->>ASSEMBLE: ffprobe validate duration + file integrity
    ASSEMBLE-->>API: final_video_path, thumbnail_path

    API-->>FE: GET /api/v1/video/download/{id}
    FE-->>User: MP4 download link + thumbnail
```

---

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/api/v1/video/start` | Start a new video pipeline session |
| `GET` | `/api/v1/video/checkpoint/{id}` | Retrieve current pipeline state |
| `POST` | `/api/v1/video/resume` | Resume from HITL checkpoint with approved script |
| `GET` | `/api/v1/video/stream/{id}` | SSE stream for real-time status updates |
| `GET` | `/api/v1/video/download/{id}` | Download the final MP4 |

---

## VideoState — Single Source of Truth

The entire pipeline runs on a single `VideoState` TypedDict object passed between every LangGraph node.

```
VideoState
├── mode                    "autonomous" | "youtube"
├── youtube_urls            [] | ["url1", "url2", ...]
├── target_duration_seconds e.g. 60
├── script_style            "engaging" | "educational" | ...
├── candidate_hooks         [CandidateVariant × 5]
├── candidate_scripts       [CandidateVariant × 3]
├── candidate_thumbnails    [CandidateVariant × 5]
├── selected_hook           CandidateVariant
├── selected_script         CandidateVariant
├── selected_thumbnail      CandidateVariant
├── script_scenes           [SceneData × N]
│   └── SceneData
│       ├── voiceover_script
│       ├── visual_generation_prompt
│       ├── subtitle_animation_style
│       ├── audio_file_path
│       ├── image_file_path (→ image_path in assembler)
│       ├── start_time_seconds
│       └── end_time_seconds
├── seo_title
├── seo_description
├── seo_tags
├── thumbnail_path          thumbnails/thumbnail_{session_id}.jpg
├── final_video_path        tmp/avpmas_output/video_{session_id}.mp4
├── background_music_path
├── render_status           RenderStatus enum
├── active_division
├── error_logs              [str]
├── retry_count
└── session_id
```

---

## RenderStatus Lifecycle

```
PENDING → EXTRACTING → SCRIPTING → JUDGING → HITL_PAUSED
→ GENERATING_ASSETS → ASSEMBLING → PUBLISHING → COMPLETED
                                              ↘ FAILED → RECOVERING
```

Every node reads and writes `render_status` to control flow. The CEO agent checks this status on re-entry to route failure recovery.
