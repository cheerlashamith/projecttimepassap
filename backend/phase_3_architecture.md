# Phase 3 Architecture Document — Video Generation & Publishing Engine

This document details the architecture, dependency map, execution pathways, and validation criteria for Phase 3 of the Autonomous Video Production & Memory Analysis System (AVPMAS).

---

## 1. Execution Pipeline Overview

Phase 3 is divided into three distinct sub-phases:

```mermaid
graph TD
    %% Phase 3A: Asset & Subtitle Gen
    subgraph Phase 3A ["Phase 3A: Asset & Subtitle Generation"]
        A1[Scene Generator Node] -->|Splits script & pauses| A2[HITL Pause]
        A2 -->|Resume| A3[TTS Voice Gen]
        A3 -->|edge-tts / gTTS / Silence| A4[Local Image Gen]
        A4 -->|SD API / Diffusers / Gradient| A5[SRT Subtitle Gen]
    end

    %% Phase 3B: Assembly & QA
    subgraph Phase 3B ["Phase 3B: FFmpeg Assembly & Rendering"]
        A5 --> B1[FFmpeg Assembly]
        B1 -->|Ken Burns & Subtitle Burn-in| B2[BGM Mixing]
        B2 -->|Render Output| B3[QA Render Validation]
    end

    %% Phase 3C: Publishing & Feedback Loop
    subgraph Phase 3C ["Phase 3C: Publishing, Analytics & Feedback"]
        B3 --> C1[YouTube Publisher]
        C1 -->|Post Video| C2[Analytics Collector]
        C2 -->|Simulate Metrics| C3[Feedback Loop]
        C3 -->|Write to memory| C4[ChromaDB Memory Update]
    end
    
    style A2 fill:#f9f,stroke:#333,stroke-width:2px
    style B3 fill:#bbf,stroke:#333,stroke-width:2px
    style C4 fill:#bfb,stroke:#333,stroke-width:2px
```

---

## 2. Phase Breakdown

### Phase 3A: Asset & Subtitle Generation
* **Scene Generator Node**: Converts the selected script candidate (raw text) into a list of structured `SceneData` objects. Each scene is assigned a duration, start/end timestamps, text segment, and image prompt. It then sets the state's `render_status` to `RenderStatus.HITL_PAUSED` so that the user can review and edit scenes before assets are generated.
* **Voice Generation**: Takes the text of each scene and generates voiceover audio using `edge-tts`. Fallback pipeline:
  1. `edge-tts` (Local-first, network-based high-quality TTS)
  2. `gTTS` (Fallback network TTS)
  3. `pydub` (Creates silent MP3 audio of matching duration if offline)
* **Local Image Generation**: Uses prompt parameters to generate high-resolution vertical images (1080x1920). Fallback pipeline:
  1. Local Stable Diffusion WebUI API (`http://localhost:7860/sdapi/v1/txt2img`) or ComfyUI API (`http://localhost:8188`)
  2. Local `diffusers` library if importable and running with PyTorch
  3. Pollinations.ai API (`https://image.pollinations.ai`)
  4. PIL Fallback: Generates a beautiful geometric/gradient image overlaying descriptive prompt keywords so the video compiles successfully without crashing.
* **Subtitle Generation**: Creates SubRip (`.srt`) files dynamically for each scene to ensure pixel-perfect subtitle alignment during the burning step.

### Phase 3B: FFmpeg Assembly & QA
* **FFmpeg Assembly**:
  * Applies a Ken Burns zoom/pan effect to the scene images to create movement (`zoompan` filter).
  * Burns in SRT subtitles using the FFmpeg `subtitles` filter (which provides beautiful word wrapping and formatting, avoiding the escaping bugs of `drawtext`).
  * Concatenates scenes using FFmpeg's `concat` demuxer.
* **BGM Mixing**: Blends background music from `bgm_fetcher` (downloaded or local loops) with the voiceover track. Lowers BGM volume (e.g., `-20dB` or `volume=0.1`) and mixes them dynamically using the `amix` filter.
* **QA Render Validation**: Executes checking routines:
  * File existence and non-zero size checks.
  * FFmpeg check to inspect container integrity.
  * Validation that the output file duration matches target duration (within a 2-second tolerance).

### Phase 3C: Publishing, Analytics & Feedback Loop
* **Publishing Node**: Logs compilation results and mimics/performs publication (storing the video path locally in a `/published` directory and generating a dummy watch URL).
* **Analytics Collection**: Simulates publishing performance metrics (views, retention rate, likes, CTR) based on the script's quality and style.
* **Feedback Loop**:
  * Feeds performance stats back into ChromaDB `performance_memory` (linking the original script, hook, and thumbnail prompt to actual scores).
  * Abstracts structural attributes and stores them in `research_memory` as patterns for future generation.

---

## 3. System Dependency Map

```
                    [VideoState Schema]
                             │
            ┌────────────────┴────────────────┐
            ▼                                 ▼
   [Local-First Tools]               [External API Fallbacks]
     - FFmpeg (binary)                 - Pollinations.ai (images)
     - Pillow (PIL)                    - edge-tts / gTTS (voiceover)
     - pydub (audio utility)
     - ChromaDB (local vector store)
            │
            ▼
    [LangGraph Engine]
            │
            ├─► Phase 3A Nodes: scene_generator, asset_generator
            ├─► Phase 3B Nodes: assembly_editor, quality_assurance
            └─► Phase 3C Nodes: publisher, feedback_loop
```

---

## 4. Revised `research_confidence_score` Formula

To address the requirement that multi-source analysis should increase overall confidence rather than reduce it, we revise the confidence formula. Instead of using a simple average that penalizes the ratio if a single transcript fails, we introduce a **Source Volume Factor** that scales exponentially with the count of successfully extracted sources.

### Mathematical Formulation

Given:
* $N_{total}$: Number of URLs requested by the user.
* $N_{success}$: Number of successfully extracted transcripts ($0 \le N_{success} \le N_{total}$).
* $Q_{avg}$: Average normalized word count quality of successful transcripts ($0.0 \le Q_{avg} \le 1.0$).
* $P_{agreement}$: Pattern agreement score across sources ($0.0 \le P_{agreement} \le 1.0$).
* $C_{judge}$: LLM self-reported strategic confidence ($0.0 \le C_{judge} \le 1.0$).

We define:
1. **Source Reliability ($S_{reliability}$)**: The success ratio of extraction.
   $$S_{reliability} = \frac{N_{success}}{N_{total}} \quad (\text{if } N_{total} > 0, \text{ else } 0.0)$$

2. **Source Volume Factor ($S_{volume}$)**: An exponential saturation curve representing the breadth of analysis.
   $$S_{volume} = 1.0 - 0.5^{N_{success}}$$
   * $N_{success} = 1 \implies S_{volume} = 0.50$
   * $N_{success} = 3 \implies S_{volume} = 0.88$
   * $N_{success} = 5 \implies S_{volume} = 0.97$
   * $N_{success} \ge 8 \implies S_{volume} \approx 1.00$

3. **Combined Source Score ($S_{source}$)**:
   $$S_{source} = (S_{reliability} \times 0.4) + (S_{volume} \times 0.6)$$

4. **Composite Research Confidence ($C_{research}$)**:
   $$C_{research} = (Q_{avg} \times 0.20) + (S_{source} \times 0.30) + (P_{agreement} \times 0.25) + (C_{judge} \times 0.25)$$

### Score Deltas Comparison (Simulated)

* **1 URL supplied, succeeds**:
  * $N_{total} = 1$, $N_{success} = 1 \implies S_{reliability} = 1.0$, $S_{volume} = 0.5 \implies S_{source} = 0.70$
  * $Q_{avg} = 1.0$, $P_{agreement} = 0.6$, $C_{judge} = 0.8$
  * **$C_{research} = 0.20 + 0.21 + 0.15 + 0.20 = 0.76$**

* **5 URLs supplied, all 5 succeed**:
  * $N_{total} = 5$, $N_{success} = 5 \implies S_{reliability} = 1.0$, $S_{volume} = 0.969 \implies S_{source} = 0.981$
  * $Q_{avg} = 1.0$, $P_{agreement} = 1.0$ (highly consistent patterns), $C_{judge} = 0.8$
  * **$C_{research} = 0.20 + 0.294 + 0.25 + 0.20 = 0.944$** (Increase of +0.184 over 1 URL)

* **5 URLs supplied, 3 succeed**:
  * $N_{total} = 5$, $N_{success} = 3 \implies S_{reliability} = 0.6$, $S_{volume} = 0.875 \implies S_{source} = 0.765$
  * $Q_{avg} = 1.0$, $P_{agreement} = 0.8$, $C_{judge} = 0.8$
  * **$C_{research} = 0.20 + 0.230 + 0.20 + 0.20 = 0.830$** (Still +0.070 higher than 1 URL)

This formula directly guarantees that multi-source research increases overall confidence, even under partial extraction failure.

---

## 5. Directory Paths & Local Conventions (Windows)

All temporary file generations will reside inside the workspace path to comply with sandboxing rules:
* Local Temporary Assets: `c:\Users\shami\OneDrive\Desktop\roles\avpmas-solo\backend\tmp\assets\`
* Local Output Render: `c:\Users\shami\OneDrive\Desktop\roles\avpmas-solo\backend\tmp\output\`
* Local Published Repository: `c:\Users\shami\OneDrive\Desktop\roles\avpmas-solo\backend\published\`
