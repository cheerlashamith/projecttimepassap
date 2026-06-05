import json
import re
import textwrap
from typing import List, Optional
from json_repair import repair_json
from pydantic import ValidationError
from src.core.scene_schema import SceneModel, SceneListModel
from src.core.llm_provider import llm_client
from src.core.observability import logger

MAX_RETRIES = 3

_PROMPT_TEMPLATES = [
    """\
Break this video script into {n_scenes} scenes. Output ONLY a JSON object with a "scenes" key.

Script:
\"\"\"{script}\"\"\"

Output format (copy exactly, {n_scenes} items):
{{"scenes": [
  {{"scene_index": 0, "voiceover_script": "...", "visual_generation_prompt": "...", "subtitle_animation_style": "fade"}},
  {{"scene_index": 1, "voiceover_script": "...", "visual_generation_prompt": "...", "subtitle_animation_style": "fade"}}
]}}

Rules:
- Output ONLY the JSON object. No thinking. No explanation. No markdown.
- voiceover_script: natural spoken words from the script
- visual_generation_prompt: cinematic image description (15+ characters)
- Exactly {n_scenes} objects, indexed 0 to {n_scenes_minus_one}

JSON:
""",
    """\
OUTPUT JSON ONLY. NO PROSE. NO MARKDOWN. NO EXPLANATION.

Script: {script}

Return a JSON object with a "scenes" key containing an array of {n_scenes} scene objects. Each must have:
"scene_index" (int), "voiceover_script" (string 10+ chars), "visual_generation_prompt" (string 15+ chars), "subtitle_animation_style" ("fade")

Start your response with {{"scenes": [ and end with ]}}:
""",
    """\
JSON object with "scenes" array, {n_scenes} items, no other text:

Script: {script}

{{"scenes": [
""",
]


def _strip_think_tags(text: str) -> str:
    cleaned = re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE)
    return cleaned.strip()


def _normalize_scene_keys(scene_dict: dict) -> dict:
    KEY_MAPS = {
        "voiceover_script": ["voiceover", "narration", "script", "text",
                             "spoken_text", "tts_text", "dialogue", "voiceover_text"],
        "visual_generation_prompt": ["prompt", "image_prompt", "visual_prompt",
                                     "description", "visual_description", "image",
                                     "visual", "scene_description"],
        "subtitle_animation_style": ["style", "animation", "subtitle_style",
                                    "animation_style", "subtitle"],
        "scene_index": ["index", "id", "scene_number", "number"],
    }
    normalized = dict(scene_dict)
    for canonical, aliases in KEY_MAPS.items():
        if canonical not in normalized:
            for alias in aliases:
                if alias in normalized:
                    normalized[canonical] = normalized.pop(alias)
                    break
    return normalized


def _extract_json_array(raw: str) -> str:
    raw = re.sub(r"```(?:json)?", "", raw).strip()
    start = raw.find("[")
    if start == -1:
        return raw
    depth = 0
    for i, ch in enumerate(raw[start:], start=start):
        if ch == "[":
            depth += 1
        elif ch == "]":
            depth -= 1
            if depth == 0:
                return raw[start : i + 1]
    return raw[start:]


def _try_parse(raw: str, source_label: str, use_repair: bool = True) -> Optional[SceneListModel]:
    raw = _strip_think_tags(raw)
    extracted = _extract_json_array(raw)

    to_parse = repair_json(extracted) if use_repair else extracted

    try:
        parsed = json.loads(to_parse)
    except json.JSONDecodeError as e:
        if not use_repair:
            return None
        logger.warning(f"[SceneGenerator] JSON decode failed after repair ({source_label}): {e}")
        return None

    if isinstance(parsed, list):
        scenes_raw = parsed
    elif isinstance(parsed, dict):
        scenes_raw = parsed.get("scenes", parsed.get("scene_list", []))
    else:
        return None

    normalized = []
    for i, s in enumerate(scenes_raw):
        if isinstance(s, dict):
            s = _normalize_scene_keys(s)
            if "scene_index" not in s:
                s["scene_index"] = i
            normalized.append(s)

    if not normalized:
        logger.warning(f"[SceneGenerator] No valid scene dicts found ({source_label})")
        return None

    try:
        model = SceneListModel(scenes=normalized)
        return model
    except ValidationError as e:
        logger.warning(f"[SceneGenerator] Pydantic validation failed ({source_label}): {e}")
        return None


def _scene_splitter_fallback(script: str, n_scenes: int, duration_seconds: int) -> SceneListModel:
    logger.warning("[SceneGenerator] Using scene splitter fallback.")

    sentences = re.split(r"(?<=[.!?])\s+", script.strip())
    sentences = [s.strip() for s in sentences if len(s.strip()) >= 5]

    if not sentences:
        sentences = [script.strip()]

    chunk_size = max(1, len(sentences) // n_scenes)
    raw_chunks = []
    for i in range(0, len(sentences), chunk_size):
        chunk = " ".join(sentences[i : i + chunk_size])
        if chunk:
            raw_chunks.append(chunk)

    chunks = []
    buffer = ""
    for chunk in raw_chunks:
        if buffer:
            combined = buffer + " " + chunk
        else:
            combined = chunk
        if len(combined.split()) >= 5:
            chunks.append(combined)
            buffer = ""
        else:
            buffer = combined
    if buffer:
        if chunks:
            chunks[-1] = chunks[-1] + " " + buffer
        else:
            chunks.append(buffer)

    if not chunks:
        chunks = [script.strip()]
    chunks = chunks[:n_scenes]
    while len(chunks) < min(n_scenes, 6) and chunks:
        chunks.append(chunks[-1])

    duration_per_scene = duration_seconds / len(chunks)
    scenes = []
    for i, chunk in enumerate(chunks):
        words = chunk.split()
        key_words = " ".join(words[:8]) if len(words) >= 8 else chunk
        visual_prompt = (
            f"Cinematic 9:16 vertical shot illustrating: {key_words}. "
            "High quality, vivid colors, professional lighting."
        )
        scenes.append(
            SceneModel(
                scene_index=i,
                voiceover_script=chunk,
                visual_generation_prompt=visual_prompt,
                subtitle_animation_style="fade",
                start_time_seconds=round(i * duration_per_scene, 2),
                end_time_seconds=round((i + 1) * duration_per_scene, 2),
                source="splitter_fallback",
            )
        )

    return SceneListModel(scenes=scenes)


def _sanitize_for_json(text: str) -> str:
    text = text.replace('"', "'")
    text = text.replace("\\", "/")
    text = re.sub(r"[\x00-\x1F]", "", text)
    return text


def generate_scenes(
    script: str,
    duration_seconds: int = 45,
    n_scenes: Optional[int] = None,
) -> dict:
    if n_scenes is None:
        n_scenes = max(6, min(12, duration_seconds // 5))

    n_scenes_minus_one = n_scenes - 1
    script_truncated = _sanitize_for_json(textwrap.shorten(script, width=3000, placeholder="..."))

    for attempt in range(1, MAX_RETRIES + 1):
        template = _PROMPT_TEMPLATES[min(attempt - 1, len(_PROMPT_TEMPLATES) - 1)]
        prompt = template.format(
            script=script_truncated,
            n_scenes=n_scenes,
            n_scenes_minus_one=n_scenes_minus_one,
        )

        logger.info(
            f"[SceneGenerator] Attempt {attempt}/{MAX_RETRIES} — "
            f"requesting {n_scenes} scenes, {duration_seconds}s target"
        )

        for use_json in [True, False]:
            try:
                raw = llm_client.generate(prompt, json_mode=use_json, timeout_sec=60)
            except Exception as e:
                logger.error(f"[SceneGenerator] LLM call failed on attempt {attempt}: {e}")
                continue

            if not raw or len(raw.strip()) < 20:
                logger.warning(f"[SceneGenerator] Empty/too-short LLM response on attempt {attempt}")
                continue

            result = _try_parse(raw, source_label=f"llm_attempt_{attempt}", use_repair=False)
            method = "llm" if result else None

            if result is None:
                logger.info(f"[SceneGenerator] Attempting json_repair on attempt {attempt}...")
                result = _try_parse(raw, source_label=f"repaired_attempt_{attempt}", use_repair=True)
                if result:
                    method = "repaired"
                    for s in result.scenes:
                        s.source = "repaired"

            if result is not None:
                logger.info(
                    f"[SceneGenerator] Success via '{method}' on attempt {attempt}. "
                    f"{len(result.scenes)} scenes produced."
                )
                return {"scene_list": result, "method": method, "attempt": attempt}

        logger.warning(f"[SceneGenerator] Attempt {attempt} failed. Retrying...")

    fallback = _scene_splitter_fallback(script, n_scenes, duration_seconds)
    logger.info(
        f"[SceneGenerator] Fallback produced {len(fallback.scenes)} scenes from script splitter."
    )
    return {"scene_list": fallback, "method": "splitter_fallback", "attempt": 0}
