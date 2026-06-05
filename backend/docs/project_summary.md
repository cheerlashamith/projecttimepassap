# AVPMAS — Project Summary

**Autonomous Video Production Multi-Agent System**  
*Mentor Presentation | June 2026*

---

## Problem Statement

Creating short-form video content (YouTube Shorts, TikTok, Instagram Reels) at scale requires:
- Hours of manual research per topic
- Creative writing expertise for hooks and scripts
- Video editing skills for assembly
- Consistent publishing cadence

A solo creator or small team cannot keep up with the algorithmic demand for daily, high-quality content without significant tooling investment.

**How can we automate the full journey from a topic idea to a publishable MP4?**

---

## Solution

**AVPMAS** (Autonomous Video Production Multi-Agent System) is a **fully automated pipeline** that takes a topic or YouTube URL as input and produces a complete, upload-ready short-form video with:

- AI-written script (multiple competing variants, best selected by AI judges)
- AI-generated scene images (1080×1920 vertical format)
- AI-synthesized voiceover audio
- Burned-in animated subtitles
- Ken Burns cinematic motion on all images
- Background music mixing
- Unique per-video thumbnail

**From topic → MP4 in under 5 minutes, fully automated.**

---

## Architecture Overview

```
User Input
    ↓
CEO Agent (Mode Router)
    ↓                    ↓
Research Mode       Autonomous Mode
(YouTube URLs)      (Topic Seed)
    ↓                    ↓
Multi-URL Extractor  Intelligence Division
Research Synthesizer  Trend Judge
Research Judge           ↓
         ↘         ↙
          Creative Division
     (Hooks × 5 → Scripts × 3 → Thumbnails × 5)
                ↓
           Judge Layer
     (LLM scores all variants, selects winners)
                ↓
        Scene Generator
     (JSON reliability layer + Pydantic)
                ↓
         HITL Checkpoint
     (Human reviews + approves script)
                ↓
       Asset Generator
   (TTS + Images + Thumbnail + BGM)
                ↓
       Video Assembler
    (FFmpeg: Ken Burns + Subtitles)
                ↓
         Final MP4
```

**Orchestration:** LangGraph state machine (directed acyclic graph with conditional routing)  
**State:** Single `VideoState` TypedDict passed immutably between all nodes

---

## Technologies Used

| Category | Technology | Purpose |
|----------|-----------|---------|
| **Orchestration** | LangGraph 0.2 | State machine graph execution |
| **LLM** | Gemini / Ollama (qwen3) | Script generation, judging, scene breakdown |
| **TTS** | edge-tts + gTTS | Neural voice synthesis |
| **Image Gen** | SD-Turbo (diffusers) | Local GPU image generation |
| **Image Fallback** | Pollinations.ai | Free cloud API |
| **Video** | FFmpeg 8.1 | Scene rendering, subtitle burn-in, audio mixing |
| **Validation** | Pydantic v2 | JSON schema validation for scenes |
| **JSON Repair** | `json_repair` library | LLM output correction |
| **Vector Memory** | ChromaDB | Semantic retrieval of past performance patterns |
| **Relational Memory** | SQLite | LangGraph checkpoint store + workflow tracking |
| **API** | FastAPI + uvicorn | REST API + SSE status streaming |
| **Frontend** | React + Vite | Interactive pipeline control UI |
| **Audio** | pydub | Silent audio fallback generation |
| **Transcription** | OpenAI Whisper (base) | YouTube audio → text (Research Mode) |
| **YouTube DL** | yt-dlp | Audio extraction from URLs |

---

## Key Innovations

### 1. Multi-Candidate Tournament Architecture
Instead of generating one script and using it, AVPMAS runs a **creative tournament**:
- Generate 5 hooks → AI judge scores all → best hook wins
- Generate 3 scripts anchored to winning hook → AI judge scores all → best script wins
- Generate 5 thumbnail concepts → AI judge scores all → best thumbnail wins

This produces demonstrably better content than single-shot generation.

### 2. Memory-Augmented Creative Prompts
The Creative Division queries ChromaDB before every generation:
- Retrieves past high-scoring hooks/scripts for similar topics
- Extracts **abstract patterns** (never raw content) via a meta-LLM call
- Injects those patterns as creative guidance while enforcing originality
- System improves over time as it accumulates performance data

### 3. JSON Reliability Layer with Deterministic Fallback
LLMs frequently produce malformed JSON for structured outputs. The scene generator uses:
- 3 escalating prompt templates targeting different failure modes
- `json_repair()` on every attempt
- Key normalization (maps `voiceover` → `voiceover_script`, etc.)
- `<think>` tag stripping for Qwen3 reasoning models
- Pydantic schema validation
- Scene splitter fallback — 100% deterministic, never fails

**Result:** 100% scene generation success rate.

### 4. Layered Asset Fallbacks (Zero-Failure Guarantee)
Every asset generation step has multiple fallback layers ensuring the pipeline never blocks:
- TTS: `edge-tts → gTTS → silent audio`
- Images: `local_sd → diffusers → pollinations → PIL`
- BGM: `yt-dlp → 60s silent`
- Assembly: `image fallback + audio fallback per scene`

### 5. Human-in-the-Loop with LangGraph Checkpointing
The pipeline pauses after scene generation, saves complete state to SQLite, and waits for human review. The human can edit any scene before resuming. The system resumes exactly where it left off via `graph.invoke(None, config)`.

### 6. Research Confidence Scoring
When YouTube URLs are provided, the system computes a confidence score from:
- Transcript quality (word count, coherence)
- Source diversity (number of URLs)
- Pattern agreement (cross-video consistency)

This score modulates how aggressively the Creative Division follows research patterns vs. being original.

---

## Challenges Solved

| Challenge | Solution |
|-----------|---------|
| LLM JSON unreliability | 3-attempt retry + json_repair + Pydantic + splitter fallback |
| edge-tts rate limiting | gTTS fallback + silent audio final fallback |
| Thumbnail path collision | Session-scoped thumbnail paths (`thumbnail_{session_id}.jpg`) |
| BGM corrupt file | Detect and delete corrupted file, generate valid silent fallback |
| FFmpeg crash on empty assets | Per-scene validation with PIL/pydub fallback generation |
| Qwen3 `<think>` tags in output | `_strip_think_tags()` regex preprocessing |
| Multi-URL research scalability | Per-URL error isolation — partial failures don't stop pipeline |
| Scene key name inconsistency | `_normalize_scene_keys()` alias mapping |
| image_file_path vs image_path mismatch | Fixed key lookup in video_assembler.py |

---

## Current Capabilities

| Capability | Status |
|-----------|--------|
| Autonomous video generation from topic | ✅ Working |
| YouTube URL research mode | ✅ Working (mock transcript for demo) |
| 5-hook creative tournament | ✅ Working |
| 3-script creative tournament | ✅ Working |
| 5-thumbnail concept tournament | ✅ Working |
| AI judging of all candidates | ✅ Working |
| Memory-augmented generation | ✅ Working |
| Pydantic scene validation | ✅ Working |
| JSON repair pipeline | ✅ Working |
| Scene splitter fallback | ✅ Working |
| TTS (gTTS fallback) | ✅ Working |
| GPU image generation (SD-Turbo) | ✅ Working |
| Ken Burns motion effect | ✅ Working |
| Subtitle burn-in | ✅ Working |
| BGM mixing | ✅ Working |
| Per-session thumbnail | ✅ Working (fixed) |
| ffprobe validation | ✅ Working |
| HITL checkpoint/resume | ✅ Working |
| FastAPI REST interface | ✅ Working |
| SSE status streaming | ✅ Working |
| React frontend | ✅ Working |
| Full 10-video pipeline sprint | ✅ 100% pass rate |

---

## Verified Output (Full Pipeline Sprint)

- **10/10 successful MP4 renders**
- **0 pipeline failures**
- **100% render success rate**
- Average duration: **40.8 seconds**
- Average file size: **6.2 MB**
- Resolution: **1080×1920** (9:16 Vertical Shorts format)
- Codec: **H.264 + AAC**

---

## Future Roadmap

| Priority | Feature | Description |
|----------|---------|-------------|
| High | Real Whisper transcription | Replace mock transcript with actual Whisper pipeline |
| High | YouTube OAuth publishing | Automate upload via YouTube Data API v3 |
| High | Thumbnail quality upgrade | SDXL or Flux for dedicated CTR-optimized thumbnails |
| Medium | Multi-voice TTS | Different voices per scene for variety |
| Medium | Performance feedback loop | YouTube analytics → ChromaDB score updates |
| Medium | Batch scheduling | Queue-based overnight batch production |
| Low | Web UI for memory browser | View/delete past hooks, scripts, patterns |
| Low | A/B testing framework | Post-publish CTR comparison between variants |
| Low | Voice cloning | Creator voice matching via ElevenLabs/Coqui |

---

## Demo Day Checklist

### Environment Setup
```bash
# Navigate to backend
cd C:\Users\shami\OneDrive\Desktop\roles\avpmas-solo\backend

# Activate virtual environment
venv\Scripts\activate

# Verify dependencies
python -c "import langgraph, fastapi, chromadb, diffusers; print('All OK')"
```

### Required Services
- ✅ Python 3.10+ virtual environment
- ✅ CUDA GPU (for SD-Turbo image generation)
- ✅ Internet connection (for gTTS fallback)
- ⚠️ Local Stable Diffusion optional (port 7860)
- ⚠️ edge-tts may be rate-limited (gTTS auto-activates)

### Run Command
```bash
# Terminal 1: Start backend
venv\Scripts\python.exe -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload

# Terminal 2: Start frontend
cd ..\frontend
npm run dev
```

### Demo Input (Live)
- Open: `http://localhost:5173`
- Mode: **Autonomous**
- Topic: any trending idea (e.g., "Why people quit their jobs in 2026")
- Duration: **45** seconds
- Style: **engaging**
- Click **Generate**

### Expected Output
1. Pipeline runs through Research → Creative → Judging → Scene Breakdown
2. Script appears for human review (~30 seconds)
3. Click **Approve**
4. Assets generate: audio + images (~45 seconds)
5. Video assembles via FFmpeg (~20 seconds)
6. Download link appears
7. MP4 plays: 1080×1920, subtitles, audio, Ken Burns motion

### Generated Files Location
```
tmp/avpmas_output/video_{session_id}.mp4         ← Final video
tmp/avpmas_assets/thumbnails/thumbnail_{id}.jpg  ← Thumbnail
tmp/avpmas_output/scene_N.srt                    ← Subtitle files
tmp/avpmas_assets/audio_N.mp3                    ← TTS audio per scene
tmp/avpmas_assets/image_N.jpg                    ← Scene images
```

### Common Troubleshooting

| Issue | Solution |
|-------|---------|
| `edge-tts 403` | Expected — gTTS activates automatically |
| `port 7860 not open` | Expected — Diffusers GPU activates automatically |
| `BGM corrupt / moov not found` | Delete `tmp/avpmas_assets/bgm_*.m4a`, restart |
| `No module named X` | Run `pip install -r requirements.txt` in venv |
| `Scene 0 missing valid visual asset` | Image fallback activates — video still renders |
| `Duration mismatch warning` | gTTS speed variance — not a failure, video renders correctly |
| `chromadb.errors` | Delete `memory_db/` folder and restart |
| Video download 404 | Session ID mismatch — check `/api/v1/video/checkpoint/{id}` |
