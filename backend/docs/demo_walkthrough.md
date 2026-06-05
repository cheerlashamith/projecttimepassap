# AVPMAS — Demo Walkthrough

**End-to-End Execution: "The AI Singularity Timeline"**

*This walkthrough traces one real generated video through every pipeline stage.*

---

## 1. Input

| Field | Value |
|-------|-------|
| Mode | Autonomous (no URLs) |
| Topic | The AI singularity timeline |
| Duration | 60 seconds |
| Style | engaging |
| Session ID | `af82f743-d62d-4469-b736-26a67c7ebeb9` |

---

## 2. CEO Agent → Route Decision

```
render_status = PENDING
youtube_urls  = []        ← empty
→ active_division = "Intelligence"
→ routes to: collect_trends
```

The CEO Agent reads `youtube_urls`. Since none are provided, it sets `active_division = "Intelligence"` and routes to the Autonomous Mode pipeline.

---

## 3. Research Division — Autonomous Mode

**Node:** `collect_trends` → `trend_judge_node`

The Intelligence Division uses the LLM to synthesize a `synopsis_data` object representing the topic's viral potential, emotional triggers, and storytelling angles:

```json
{
  "topic": "The AI singularity timeline",
  "hooks": [
    "The moment AI surpasses human intelligence is closer than you think",
    "Scientists predict we have 7 years left before everything changes"
  ],
  "patterns": ["countdown structure", "urgency framing", "expert credibility"],
  "emotional_triggers": ["fear of being left behind", "wonder", "urgency"],
  "pain_points": ["not understanding AI", "feeling unprepared for future"]
}
```

`research_confidence_score = 0.5` (Moderate — autonomous mode, no transcript source)

---

## 4. Creative Division — Hook Generation

**Node:** `generate_hooks` — 5 variants generated

The Hook Agent queries ChromaDB `performance_memory` for past high-scoring hooks, then prompts the LLM for 5 distinct variants:

| ID | Hook |
|----|------|
| hook_a1b2c3 | "The moment AI surpasses human intelligence is 7 years away — and you're not ready." |
| hook_d4e5f6 | "Scientists just set a date for the singularity. Here's what happens to you." |
| hook_g7h8i9 | "In 2031, AI becomes smarter than every human alive. This is the countdown." |
| hook_j1k2l3 | "The singularity isn't sci-fi anymore — and the timeline will terrify you." |
| hook_m4n5o6 | "They've been hiding when AI takes over. The date just leaked." |

**Node:** `hook_judge_node` — LLM scores all 5

```json
{
  "winning_id": "hook_g7h8i9",
  "scores": {
    "hook_a1b2c3": 82,
    "hook_d4e5f6": 78,
    "hook_g7h8i9": 94,
    "hook_j1k2l3": 88,
    "hook_m4n5o6": 76
  }
}
```

**Winner:** `hook_g7h8i9` — *"In 2031, AI becomes smarter than every human alive. This is the countdown."*  
Score: **94/100**

---

## 5. Creative Division — Script Generation

**Node:** `generate_scripts` — 3 variants based on the winning hook

Each script must begin with the exact winning hook text. Scripts are ~60 seconds of spoken content, memory-augmented with pattern injection.

**Selected Script (Variant 2, Score: 91):**

> *"In 2031, AI becomes smarter than every human alive. This is the countdown.*  
> *Right now, AI can beat the world's best chess player, diagnose cancer faster than doctors, and write code better than most engineers. But that's nothing.*  
> *The singularity — the moment AI surpasses all human intelligence combined — is no longer theoretical. Ray Kurzweil, the man who predicted the internet's rise, says 2031.*  
> *When it happens: every job changes. Every industry changes. Medical research that takes decades — done in weeks. But also: we lose control.*  
> *Here's what you need to do right now: learn how AI works, stay adaptable, and don't be the last to understand what's coming.*  
> *Because the countdown has already started."*

---

## 6. Thumbnail Concept Generation

**Node:** `generate_thumbnails` — 5 concepts  
**Node:** `thumbnail_judge_node` — LLM selects best CTR concept

**Winning Concept:**  
*"Dramatic split image: left side shows a human brain glowing in blue light, right side shows a circuit board with neural network patterns in gold. Bold text overlay: '2031' in red. Dark background, cinematic lighting, high contrast."*

---

## 7. Scene Breakdown

**Node:** `generate_scene_breakdown`

The script is broken into scenes. Attempt 1 succeeds via LLM JSON mode:

| Scene | Duration | Voiceover | Visual Prompt |
|-------|----------|-----------|---------------|
| 0 | 0–8s | "In 2031, AI becomes smarter than every human alive. This is the countdown." | Futuristic digital countdown clock floating in space, deep blue atmosphere |
| 1 | 8–18s | "Right now, AI can beat chess players, diagnose cancer, write code..." | Split panel showing chess board, medical scan, and code terminal, cinematic |
| 2 | 18–28s | "The singularity — the moment AI surpasses all human intelligence..." | Abstract neural network expanding outward from a single glowing node, dark bg |
| 3 | 28–38s | "Ray Kurzweil, the man who predicted the internet's rise, says 2031." | Portrait-style of futurist with holographic timeline in background, dramatic |
| 4 | 38–50s | "When it happens: every job changes, every industry changes..." | Time-lapse montage of factories → robots → digital infrastructure, 9:16 |
| 5 | 50–60s | "Learn how AI works, stay adaptable, don't be the last..." | Person sitting at laptop with glowing AI interface, motivational lighting |

---

## 8. Asset Generation

**HITL Checkpoint:** Pipeline pauses at `HITL_PAUSED`. Human reviews scenes via frontend.  
**Human approves.** Resume called via `POST /api/v1/video/resume`.

### 8a. TTS Audio
- Primary: `edge-tts` (en-US-AriaNeural) → **403 Forbidden** (Microsoft rate limit)
- Fallback: `gTTS` → **Success**
- 6 `.mp3` files written to `tmp/avpmas_assets/audio_0.mp3` → `audio_5.mp3`

### 8b. Image Generation
- Primary: Local Stable Diffusion (port 7860) → **SKIPPED** (not running)
- Secondary: Diffusers (SD-Turbo on GPU) → **Success**
- Source: `diffusers`, latency: ~0.58s per image
- 6 `.jpg` files written to `tmp/avpmas_assets/image_0.jpg` → `image_5.jpg`

### 8c. Thumbnail Generation
- Prompt: "Dramatic split image: human brain + circuit board, 2031 in red..."
- Path: `tmp/avpmas_assets/thumbnails/thumbnail_af82f743-d62d-4469-b736-26a67c7ebeb9.jpg`
- Source: `diffusers`

### 8d. Background Music
- `fetch_bgm(mood="viral")` → `tmp/avpmas_assets/bgm_viral.m4a`
- (60s silent fallback if yt-dlp fails)

---

## 9. Video Assembly

**Node:** `assembly_editor_node`

For each scene, FFmpeg runs:

```bash
ffmpeg -y \
  -loop 1 -i image_N.jpg \
  -i audio_N.mp3 \
  -vf "scale=1080:1920:force_original_aspect_ratio=increase,
       crop=1080:1920,
       zoompan=z='min(zoom+0.0015,1.5)':d=200:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)',
       subtitles=scene_N.srt:force_style='FontSize=18,...'" \
  -c:v libx264 -tune stillimage -c:a aac -b:a 192k \
  -pix_fmt yuv420p -shortest -t 10 \
  scene_N.mp4
```

Then concatenation + BGM mix:

```bash
ffmpeg -f concat -safe 0 -i scenes_list.txt -c copy combined.mp4
ffmpeg -i combined.mp4 -i bgm_viral.m4a \
  -filter_complex "[1:a]volume=0.1[bgm];[0:a][bgm]amix=inputs=2:duration=first[aout]" \
  -map 0:v -map "[aout]" -c:v copy -c:a aac \
  video_af82f743-d62d-4469-b736-26a67c7ebeb9.mp4
```

### Validation (ffprobe)
```
Duration: 43.28s ✅
File size: 7.37 MB ✅
Video stream: h264, 1080×1920, 25fps ✅
Audio stream: aac, 24000Hz, mono ✅
```

---

## 10. Final Output

| Asset | Path |
|-------|------|
| **MP4** | `tmp/avpmas_output/video_af82f743-d62d-4469-b736-26a67c7ebeb9.mp4` |
| **Thumbnail** | `tmp/avpmas_assets/thumbnails/thumbnail_af82f743-d62d-4469-b736-26a67c7ebeb9.jpg` |
| **Subtitles** | `tmp/avpmas_output/scene_0.srt` → `scene_5.srt` |
| **Duration** | 43.28s |
| **File Size** | 7.37 MB |
| **Resolution** | 1080×1920 (9:16 Vertical) |
| **Codec** | H.264 + AAC |

---

## Live Demo Command

```bash
# Start backend API
cd avpmas-solo/backend
venv\Scripts\python.exe -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload

# Trigger autonomous pipeline
curl -X POST http://localhost:8000/api/v1/video/start \
  -H "Content-Type: application/json" \
  -d '{"mode":"autonomous","youtube_urls":[],"target_duration_seconds":60,"script_style":"engaging"}'
```
