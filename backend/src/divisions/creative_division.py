import uuid
from typing import List
from src.state_schema import VideoState, CandidateVariant, RenderStatus
from src.core.llm_provider import llm_client
from src.core.observability import logger
from src.memory.vector_store import memory_db
from src.core.scene_generator import generate_scenes, MAX_RETRIES

def extract_patterns_from_memory(topic: str, content_type: str) -> str:
    """Retrieves successful past candidates — FAST PATH: skip LLM if no good data."""
    try:
        results = memory_db.performance_memory.query(
            query_texts=[topic],
            n_results=3,
            where={"type": content_type}
        )
        
        if not results or not results.get("metadatas") or not results["metadatas"][0]:
            return ""
            
        # Find the highest scoring one
        best_meta = sorted(results["metadatas"][0], key=lambda x: x.get("score", 0), reverse=True)[0]
        best_content = best_meta.get("content", "")
        best_score = best_meta.get("score", 0)
        
        if best_score < 70 or not best_content:
            return ""
        
        # Return the raw content as guidance — skip the extra LLM call for pattern extraction
        # This saves 15-30s per call
        logger.info(f"Retrieved memory pattern for {content_type} (score={best_score})", extra={"division": "Creative", "agent": "Memory"})
        return f"- Past winning {content_type} (score {best_score}): {best_content[:200]}"
    except Exception as e:
        logger.error(f"Failed to extract memory patterns: {e}")
        return ""


def extract_research_patterns(topic: str, pattern_type: str) -> str:
    """
    Retrieves cross-video pattern abstractions from research_memory.
    These are structural/emotional abstractions — never raw content.
    """
    try:
        results = memory_db.query_research_patterns(
            topic=topic,
            pattern_type=pattern_type,
            n_results=3,
            min_score=0.0
        )
        if not results:
            return ""
        lines = [f"- {r['pattern']}" for r in results]
        combined = "\n".join(lines)
        logger.info(
            f"Research memory: {len(results)} {pattern_type} pattern(s) retrieved.",
            extra={"division": "Creative", "agent": "Memory"}
        )
        return combined
    except Exception as e:
        logger.error(f"Failed to retrieve research patterns: {e}")
        return ""


def _confidence_guidance(confidence: float) -> str:
    """Returns prompt guidance based on research_confidence_score."""
    if confidence >= 0.75:
        return "High research confidence. Closely follow the structural patterns provided above."
    elif confidence >= 0.4:
        return "Moderate research confidence. Use patterns as loose guidance while maintaining originality."
    else:
        return "Low research confidence. Use patterns only as inspiration — prioritize original creative choices."

def generate_hooks(state: VideoState) -> VideoState:
    """Generates hook variants."""
    state["render_status"] = RenderStatus.SCRIPTING
    state["active_division"] = "Creative"
    logger.info("Hook Agent generating...", extra={"division": "Creative", "agent": "HookAgent"})
    
    synopsis = state.get("synopsis_data") or {}
    topic = synopsis.get("topic", state.get("mode"))
    style = state.get("script_style", "engaging")
    confidence = state.get("research_confidence_score") or 0.0

    # Performance memory patterns (past winning hooks)
    perf_patterns = extract_patterns_from_memory(topic, "hook")
    # Research memory patterns (cross-video structural abstractions)
    research_patterns = extract_research_patterns(topic, "hook")
    # Inline hooks from synopsis_data if Research Judge provided them
    synopsis_hooks = synopsis.get("hooks", [])

    guidance_parts = []
    if research_patterns:
        guidance_parts.append(f"Cross-video hook patterns (abstractions):\n{research_patterns}")
    if perf_patterns:
        guidance_parts.append(f"Past performance patterns:\n{perf_patterns}")
    if synopsis_hooks:
        guidance_parts.append(f"Proven hook structures from research:\n" + "\n".join(f"- {h}" for h in synopsis_hooks[:3]))
    if guidance_parts:
        guidance_parts.append(_confidence_guidance(confidence))
        guidance_parts.append("Generate NEW content inspired by these patterns. Do NOT copy any of the above.")

    pattern_injection = ("\n\nGuidance from research memory:\n" + "\n\n".join(guidance_parts)) if guidance_parts else ""

    prompt = f"Write a single extremely engaging, punchy, 1-2 sentence hook for a video about {topic} in a {style} style.{pattern_injection} ONLY output the hook itself."
    
    hooks: List[CandidateVariant] = []
    for i in range(1):
        variant_prompt = prompt + f" Focus on making it unique variant #{i+1}."
        content = llm_client.generate(variant_prompt, timeout_sec=60).strip()
        if not content:
            content = f"Hook variant {i+1} for {topic}"
        hooks.append({"id": f"hook_{uuid.uuid4().hex[:8]}", "content": content, "score": None})
        
    state["candidate_hooks"] = hooks
    if hooks:
        state["selected_hook"] = hooks[0]
    return state

def generate_scripts(state: VideoState) -> VideoState:
    """Generates script variants based on the winning hook."""
    state["active_division"] = "Creative"
    logger.info("Script Agent generating...", extra={"division": "Creative", "agent": "ScriptAgent"})
    
    synopsis = state.get("synopsis_data") or {}
    topic = synopsis.get("topic", state.get("mode"))
    style = state.get("script_style", "engaging")
    winning_hook = state.get("selected_hook", {}).get("content", "Welcome!")
    duration = state.get("target_duration_seconds", 60)
    confidence = state.get("research_confidence_score") or 0.0

    perf_patterns = extract_patterns_from_memory(topic, "script")
    research_patterns = extract_research_patterns(topic, "storytelling")
    synopsis_patterns = synopsis.get("patterns", [])
    emotional_triggers = synopsis.get("emotional_triggers", [])
    pain_points = synopsis.get("pain_points", [])

    guidance_parts = []
    if research_patterns:
        guidance_parts.append(f"Storytelling structures from research:\n{research_patterns}")
    if synopsis_patterns:
        guidance_parts.append("Proven narrative patterns:\n" + "\n".join(f"- {p}" for p in synopsis_patterns[:3]))
    if emotional_triggers:
        guidance_parts.append("Emotional triggers to incorporate:\n" + "\n".join(f"- {t}" for t in emotional_triggers[:3]))
    if pain_points:
        guidance_parts.append("Audience pain points to address:\n" + "\n".join(f"- {p}" for p in pain_points[:3]))
    if perf_patterns:
        guidance_parts.append(f"Past performance patterns:\n{perf_patterns}")
    if guidance_parts:
        guidance_parts.append(_confidence_guidance(confidence))
        guidance_parts.append("Generate NEW script content. Do NOT copy any of the above.")

    pattern_injection = ("\n\nGuidance from research memory:\n" + "\n\n".join(guidance_parts)) if guidance_parts else ""

    prompt = (
        f"Write a video script about {topic} in a {style} style. "
        f"The script MUST start with this exact hook: '{winning_hook}'\n"
        f"The video should be approximately {duration} seconds long.{pattern_injection}\n"
        f"Output ONLY the script text, do not include visual cues or brackets."
    )
    
    scripts: List[CandidateVariant] = []
    for i in range(1):
        variant_prompt = prompt + f"\nMake this variant #{i+1} unique in its narrative approach."
        content = llm_client.generate(variant_prompt, timeout_sec=60).strip()
        if not content:
            content = f"Script variant {i+1} starting with {winning_hook}"
        scripts.append({"id": f"script_{uuid.uuid4().hex[:8]}", "content": content, "score": None})
        
    state["candidate_scripts"] = scripts
    if scripts:
        state["selected_script"] = scripts[0]
    return state

def generate_thumbnails(state: VideoState) -> VideoState:
    """Generates thumbnail prompt variants based on the winning script."""
    state["active_division"] = "Creative"
    logger.info("Thumbnail Agent generating...", extra={"division": "Creative", "agent": "ThumbnailAgent"})
    
    synopsis = state.get("synopsis_data") or {}
    topic = synopsis.get("topic", state.get("mode"))
    winning_script = state.get("selected_script", {}).get("content", topic)
    script_context = winning_script[:500] if winning_script else topic
    confidence = state.get("research_confidence_score") or 0.0

    perf_patterns = extract_patterns_from_memory(topic, "thumbnail")
    research_patterns = extract_research_patterns(topic, "thumbnail")

    guidance_parts = []
    if research_patterns:
        guidance_parts.append(f"Thumbnail visual patterns from research:\n{research_patterns}")
    if perf_patterns:
        guidance_parts.append(f"Past performance patterns:\n{perf_patterns}")
    if guidance_parts:
        guidance_parts.append(_confidence_guidance(confidence))
        guidance_parts.append("Generate NEW thumbnail concepts. Do NOT copy any of the above.")

    pattern_injection = ("\n\nGuidance from research memory:\n" + "\n\n".join(guidance_parts)) if guidance_parts else ""

    prompt = (
        f"Based on this script snippet: '{script_context}'\n"
        f"Generate a highly clickbaity, visually striking image generation prompt for a YouTube thumbnail. "
        f"Describe the colors, the main subject, the expression, and lighting.{pattern_injection}\n"
        f"ONLY output the image prompt."
    )
    
    thumbnails: List[CandidateVariant] = []
    for i in range(1):
        variant_prompt = prompt + f"\nMake this concept #{i+1} visually distinct from others."
        content = llm_client.generate(variant_prompt, timeout_sec=60).strip()
        if not content:
            content = f"Thumbnail variant {i+1} for {topic}"
        thumbnails.append({"id": f"thumb_{uuid.uuid4().hex[:8]}", "content": content, "score": None})
        
    state["candidate_thumbnails"] = thumbnails
    if thumbnails:
        state["selected_thumbnail"] = thumbnails[0]
    return state


def generate_scene_breakdown(state: VideoState) -> VideoState:
    """
    JSON Reliability Layer: converts selected_script prose into validated
    SceneModel objects using the 3-attempt retry stack + splitter fallback.

    This node runs after thumbnail_judge and before asset generation.
    Target: 6-12 scenes, 30-60 seconds, 9:16 vertical short-form.
    """
    logger.info(
        "Scene Breakdown Agent starting...",
        extra={"division": "Creative", "agent": "SceneBreakdown"}
    )

    selected_script = state.get("selected_script") or {}
    script_text = selected_script.get("content", "") if isinstance(selected_script, dict) else ""

    if not script_text or len(script_text.strip()) < 20:
        # No script content — build a minimal placeholder so pipeline never halts
        logger.warning(
            "[SceneBreakdown] No selected_script content found. "
            "Using topic as script seed.",
            extra={"division": "Creative", "agent": "SceneBreakdown"}
        )
        synopsis = state.get("synopsis_data") or {}
        topic = synopsis.get("topic", state.get("mode", "interesting topic"))
        script_text = (
            f"Today we explore {topic}. "
            f"Here is what you need to know. "
            f"This changes everything about how we think about {topic}. "
            f"Let's break it down step by step. "
            f"The key insight is that {topic} matters more than ever. "
            f"Here is why this affects you right now."
        )

    duration = state.get("target_duration_seconds") or 45

    result = generate_scenes(script=script_text, duration_seconds=duration)
    scene_list = result["scene_list"]
    method = result["method"]
    attempt = result["attempt"]

    scenes = scene_list.to_state_format()

    logger.info(
        f"[SceneBreakdown] {len(scenes)} scenes generated via '{method}' "
        f"(attempt={attempt}).",
        extra={"division": "Creative", "agent": "SceneBreakdown"}
    )

    state["script_scenes"] = scenes

    # Track scene generation method for benchmarking
    state["error_logs"] = state.get("error_logs") or []
    if method == "splitter_fallback":
        state["error_logs"].append(
            f"[SceneBreakdown] Used splitter fallback after {MAX_RETRIES} LLM attempts."
        )

    # Populate SEO fields if not already set
    if not state.get("seo_title"):
        synopsis = state.get("synopsis_data") or {}
        topic = synopsis.get("topic", "AI Shorts")
        state["seo_title"] = topic[:100]
        state["seo_description"] = f"A short-form video about {topic}."
        state["seo_tags"] = [topic.lower().replace(" ", "-"), "shorts", "ai"]

    state["render_status"] = RenderStatus.GENERATING_ASSETS

    return state
