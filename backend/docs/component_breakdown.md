# AVPMAS — Component Breakdown

**Detailed reference for every component in the system.**

---

## 1. CEO Agent

**File:** [`src/divisions/ceo_agent.py`](../src/divisions/ceo_agent.py)

### Responsibilities
- Acts as the **entry point** of the LangGraph state machine
- Performs **binary mode routing** based on `youtube_urls` presence
- Implements **failure recovery** by detecting `FAILED` status and incrementing `retry_count`

### Routing Logic

```python
if youtube_urls:           → active_division = "Research"
else:                      → active_division = "Intelligence"

if render_status == FAILED → active_division = "CEO" (recovery)
```

### Decision Making
- No ML scoring — pure conditional logic on state fields
- Stateless: does not persist any data itself
- On `FAILED`: increments `retry_count`, sets `render_status = RECOVERING`

---

## 2. Research Division

### 2a. Autonomous Mode — Intelligence Division
**File:** [`src/divisions/intelligence_division.py`](../src/divisions/intelligence_division.py)

- Uses LLM to autonomously generate a `synopsis_data` object from a topic seed
- No external data source required
- Output: `synopsis_data` dict with `topic`, `hooks`, `patterns`, `emotional_triggers`, `pain_points`
- Routes through: `trend_judge_node` for quality scoring

### 2b. Single/Multi-URL Research Mode — Multi-URL Extractor
**File:** [`src/divisions/research_division.py`](../src/divisions/research_division.py)

- Accepts 1–20 YouTube URLs from the user
- For each URL:
  1. `yt-dlp` downloads audio (`.m4a`)
  2. OpenAI Whisper (`base` model) transcribes audio to text
  3. Transcript stored in `state["transcripts"]` array
- Handles partial failures: continues even if some URLs fail
- Produces raw transcript text for the Synthesizer

### 2c. Research Synthesizer
**File:** [`src/divisions/research_synthesizer.py`](../src/divisions/research_synthesizer.py)

- Consumes all transcripts → LLM extracts:
  - Cross-video hook patterns
  - Emotional triggers
  - Audience pain points
  - Narrative storytelling structures
- Stores **pattern abstractions** (never raw content) into `research_memory` (ChromaDB)
- Produces unified `synopsis_data` format (same schema as Autonomous Mode — both paths converge)

### 2d. Research Judge
**File:** [`src/judges/research_judge.py`](../src/judges/research_judge.py)

- Computes `research_confidence_score` (0.0–1.0):
  - Transcript quality score (word count, coherence)
  - Source count multiplier (more URLs = higher confidence)
  - Pattern agreement score (cross-video consistency)
- `research_confidence_score` modulates Creative Division prompt aggressiveness:
  - `≥ 0.75` → Follow research patterns closely
  - `0.4–0.75` → Use patterns as loose guidance
  - `< 0.4` → Prioritize original creative choices

---

## 3. Creative Division

**File:** [`src/divisions/creative_division.py`](../src/divisions/creative_division.py)

### Memory-Augmented Prompt Construction

Before every generation step, the Creative Division:
1. Queries `performance_memory` (ChromaDB) for past high-scoring content on similar topics
2. Queries `research_memory` for cross-video pattern abstractions
3. Extracts structural/emotional patterns (never raw content) using a meta-LLM call
4. Injects patterns into the generation prompt as guidance
5. Instructs the LLM: *"Generate NEW content inspired by these patterns"*

### 3a. Hook Generation
- **Count:** 5 variants per run
- **Prompt inputs:** topic, style, confidence guidance, memory patterns, synopsis hooks
- **Uniqueness enforcement:** Each variant prompt appended with `"Make this variant #N unique"`
- **Output:** `state["candidate_hooks"]` = list of 5 `CandidateVariant` objects

### 3b. Script Generation
- **Count:** 3 variants per run
- **Constraint:** Must begin with exact winning hook text
- **Duration-aware:** `target_duration_seconds` passed to prompt
- **Memory injection:** storytelling structures, emotional triggers, pain points from synopsis
- **Output:** `state["candidate_scripts"]` = list of 3 `CandidateVariant` objects

### 3c. Thumbnail Concept Generation
- **Count:** 5 concepts per run
- **Script-grounded:** First 500 chars of winning script passed as context
- **Output:** Text prompts describing image composition, colors, subject, lighting
- **Not images yet** — rendering happens in Asset Generator

### 3d. Scene Breakdown
- Converts selected_script prose → structured `SceneData` list
- Full 3-attempt retry stack + splitter fallback (see Scene Generator)
- Sets `seo_title`, `seo_description`, `seo_tags` if not already set

---

## 4. Judge Layer

All judges follow the same pattern:
1. Format candidates for the LLM
2. Request structured JSON scoring response
3. Strip markdown code fences if present
4. Parse JSON → extract `winning_id` + `scores`
5. Store all candidates + scores in ChromaDB `performance_memory`
6. Write winner to `state["selected_*"]`
7. Fallback to `candidates[0]` on parse error

### 4a. Hook Judge
**File:** [`src/judges/hook_judge.py`](../src/judges/hook_judge.py)

**Scoring criteria:** virality potential, audience retention, curiosity gap

```json
{
  "winning_id": "hook_xyz",
  "scores": {"hook_abc": 82, "hook_xyz": 94}
}
```
Score range: 0–100. Mapped to `{virality_score, retention_score, composite_score}` normalized to 0–1.

### 4b. Script Judge
**File:** [`src/judges/script_judge.py`](../src/judges/script_judge.py)

**Scoring criteria:** pacing, narrative arc, retention potential, hook integration

Evaluates truncated scripts (first 1000 chars) to keep token usage bounded.

### 4c. Thumbnail Judge
**File:** [`src/judges/thumbnail_judge.py`](../src/judges/thumbnail_judge.py)

**Scoring criteria:** CTR potential, visual impact, emotional trigger, clarity

Selects which text prompt will be used to generate the actual thumbnail image.

### 4d. Research Judge
**File:** [`src/judges/research_judge.py`](../src/judges/research_judge.py)

**Scoring criteria:** transcript quality, pattern coherence, source diversity

Computes `research_confidence_score` used throughout Creative Division.

### 4e. Trend Judge
**File:** [`src/judges/trend_judge.py`](../src/judges/trend_judge.py)

**Scoring criteria:** topic virality, current relevance, audience appeal

Routes autonomous mode topics before creative generation.

---

## 5. Scene Generation Layer

**File:** [`src/core/scene_generator.py`](../src/core/scene_generator.py)

### Scene Count Formula
```python
n_scenes = max(6, min(12, duration_seconds // 5))
# 30s → 6 scenes | 60s → 12 scenes | clamped to 6-12
```

### 3-Attempt Retry Stack

| Attempt | Prompt Style | Description |
|---------|--------------|-------------|
| 1 | Structured with format example | Full JSON schema with exact field names and rules |
| 2 | Ultra-compact strict | Minimal, uppercase directive — forces JSON-only output |
| 3 | Chain-of-thought suppressed | Starts with `[` to force array continuation |

### JSON Repair Pipeline
Each attempt goes through:
1. `_strip_think_tags()` — removes `<think>...</think>` blocks from Qwen3 reasoning mode
2. `_extract_json_array()` — extracts first `[...]` block, strips markdown fences
3. `json_repair()` — fixes common malformations (trailing commas, unquoted keys)
4. `json.loads()` — standard parse
5. `_normalize_scene_keys()` — maps LLM alias keys to canonical names:
   - `voiceover / narration / script / text` → `voiceover_script`
   - `prompt / image_prompt / visual_prompt` → `visual_generation_prompt`
6. Pydantic `SceneListModel` validation — enforces field types and constraints

### Scene Splitter Fallback
When all 3 LLM attempts fail, the deterministic splitter activates:
- Splits script on sentence boundaries (`[.!?]`)
- Merges into N chunks ensuring ≥ 5 words per chunk
- Auto-generates visual prompts: `"Cinematic 9:16 vertical shot illustrating: {first 8 words}"`
- Always produces valid output — pipeline never halts

### Pydantic Validation (SceneModel)
```python
class SceneModel(BaseModel):
    scene_index: int
    voiceover_script: str          # min length: 10 chars
    visual_generation_prompt: str  # min length: 15 chars
    subtitle_animation_style: str  # default: "fade"
    start_time_seconds: float
    end_time_seconds: float
    source: str                    # "llm" | "repaired" | "splitter_fallback"
```

---

## 6. Asset Generation Layer

**File:** [`src/agents/assets.py`](../src/agents/assets.py)

### 6a. TTS Pipeline
**File:** [`src/utils/tts_engine.py`](../src/utils/tts_engine.py)

| Priority | Engine | Description |
|----------|--------|-------------|
| 1 | `edge-tts` (en-US-AriaNeural) | Microsoft neural TTS — high quality, async |
| 2 | `gTTS` | Google Text-to-Speech — reliable fallback |
| 3 | Silent audio (pydub) | 3-second silence — prevents assembly failure |

- Windows asyncio policy set to `WindowsSelectorEventLoopPolicy`
- Retries: 3 attempts with exponential backoff per engine
- Output: `tmp/avpmas_assets/audio_{i}.mp3`

### 6b. Image Generation Pipeline
**File:** [`src/utils/image_generator.py`](../src/utils/image_generator.py)

| Priority | Source | Condition |
|----------|--------|-----------|
| 1 | Local Stable Diffusion (A1111) | Port 7860 reachable |
| 2 | Diffusers (SD-Turbo, GPU) | CUDA GPU available |
| 3 | Pollinations.ai API | Network available, free tier |
| 4 | PIL synthetic image | Always available fallback |

- Output format: 1080×1920 JPEG (9:16 vertical)
- SD-Turbo: 2 inference steps, guidance_scale=0.0 (ultra-fast)
- PIL fallback: dark gradient + red badge + text overlay

### 6c. Thumbnail Generation
**File:** `src/utils/image_generator.py → generate_thumbnail()`

- Uses same image generation priority chain
- Saves to **unique per-session path**: `tmp/avpmas_assets/thumbnails/thumbnail_{session_id}.jpg`
- Prevents collision between concurrent sessions or sequential runs

### 6d. Background Music
**File:** [`src/utils/bgm_fetcher.py`](../src/utils/bgm_fetcher.py)

- Fetches royalty-free audio via `yt-dlp` from YouTube
- Cached: if file exists, skips download
- Fallback: 60-second silent `.m4a` generated by pydub

---

## 7. Video Assembly Layer

**File:** [`src/utils/video_assembler.py`](../src/utils/video_assembler.py)

### Per-Scene FFmpeg Command
```bash
ffmpeg -y \
  -loop 1 -i {image_path} \
  -i {audio_path} \
  -vf "scale=1080:1920:force_original_aspect_ratio=increase,
       crop=1080:1920,
       zoompan=z='min(zoom+0.0015,1.5)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',
       subtitles={srt_path}:force_style='FontSize=18,PrimaryColour=&H00FFFFFF,...'" \
  -c:v libx264 -tune stillimage \
  -c:a aac -b:a 192k \
  -pix_fmt yuv420p -shortest -t {duration} \
  scene_{i}.mp4
```

**Ken Burns effect:** `zoompan` filter with 0.15% zoom increment per frame, capped at 1.5× — creates smooth camera motion from static images.

**Subtitle rendering:** SRT file burned into video via `libass` subtitle filter with white text, black outline, bottom alignment.

### Concatenation
```bash
ffmpeg -f concat -safe 0 -i scenes_list.txt -c copy combined.mp4
```

### BGM Mixing (10% volume)
```bash
ffmpeg -i combined.mp4 -i bgm.m4a \
  -filter_complex "[1:a]volume=0.1[bgm];[0:a][bgm]amix=inputs=2:duration=first[aout]" \
  -map 0:v -map "[aout]" -c:v copy -c:a aac output.mp4
```

### Validation
- `ffprobe` checks: file existence, file size > 0, duration within 2s of target
- Duration mismatch → warning (not failure) to handle gTTS speed variance

---

## 8. Memory Layer

**File:** [`src/memory/vector_store.py`](../src/memory/vector_store.py)

### ChromaDB Collections

| Collection | Purpose | Written By | Read By |
|------------|---------|------------|---------|
| `performance_memory` | Hook/Script scores from judge evaluations | Hook Judge, Script Judge | Creative Division |
| `research_memory` | Cross-video pattern abstractions (never raw content) | Research Synthesizer | Creative Division |
| `content_memory` | Top-scoring hook text for retrieval | Hook Judge | Creative Division |
| `failure_memory` | Error classifications for recovery | Error handlers | CEO Agent |
| `quality_benchmarks` | Reference quality thresholds | Manual / QA | QA Judge |

### SQLite Checkpoint Store (LangGraph)
- File: `checkpoints.sqlite`
- Stores complete `VideoState` snapshots at every node boundary
- Enables HITL (Human-in-the-Loop) pausing and resuming
- Thread-safe via `check_same_thread=False`

### Retrieval Process
```python
# Example: Creative Division querying past performance patterns
results = memory_db.performance_memory.query(
    query_texts=[topic],      # semantic similarity search
    n_results=3,
    where={"type": "hook"}    # metadata filter
)
# Returns top-3 semantically similar past hooks for the topic
```

### Research Memory Schema
```python
{
    "pattern": "abstract_pattern_text",
    "pattern_type": "hook | storytelling | thumbnail | trigger",
    "composite_score": 0.0-1.0,
    "topic": "source topic",
    "source_count": int
}
```
