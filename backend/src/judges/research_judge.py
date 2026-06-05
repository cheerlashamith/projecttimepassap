"""
Research Judge Node

Scores the extracted pattern abstractions from the Research Synthesizer.
Produces a unified synopsis_data (identical schema to Autonomous Mode output)
and a research_confidence_score reflecting:

  - transcript_quality_score  (avg word count normalized to 1000 words = 1.0)
  - source_coverage_score     (source_count / url_count ratio)
  - pattern_agreement_score   (how consistently patterns appear across sources)
  - judge_confidence          (LLM self-reported confidence from scoring step)

Also writes top-5 scored patterns back to ChromaDB research_memory with scores.
"""
import json
import hashlib
import math
from typing import List, Dict, Any, Optional
from src.state_schema import VideoState
from src.core.llm_provider import llm_client
from src.core.observability import logger
from src.memory.vector_store import memory_db


def _calculate_transcript_quality(transcripts: List[Dict[str, Any]]) -> float:
    """
    Transcript quality: avg word count of successful transcripts,
    normalized so 1000 words = 1.0, capped at 1.0.
    """
    successful = [t for t in transcripts if t["status"] == "success"]
    if not successful:
        return 0.0
    avg_words = sum(t.get("word_count", 0) for t in successful) / len(successful)
    return min(avg_words / 1000.0, 1.0)


def _calculate_pattern_agreement(report: Dict[str, Any]) -> float:
    """
    Pattern agreement: average number of patterns per category normalized.
    More patterns found = higher agreement signal across sources.
    Target = 3 patterns per category for score of 1.0.
    """
    pattern_keys = [
        "hook_patterns", "storytelling_structures", "emotional_triggers",
        "cta_patterns", "thumbnail_patterns", "pain_points", "retention_techniques"
    ]
    totals = [len(report.get(k, [])) for k in pattern_keys]
    if not totals:
        return 0.0
    avg = sum(totals) / len(totals)
    return min(avg / 3.0, 1.0)


def _build_scoring_prompt(report: Dict[str, Any]) -> str:
    """Builds the prompt to score and select patterns."""
    patterns = []
    for key in ["hook_patterns", "storytelling_structures", "emotional_triggers",
                "cta_patterns", "thumbnail_patterns", "pain_points", "retention_techniques"]:
        for p in report.get(key, []):
            patterns.append(f"[{key}] {p}")
            if len(patterns) >= 30:
                break

    if not patterns:
        return ""
        
    try:
        # Feed loop: Query past top performing topics/hooks
        topic_query = report.get("storytelling_structures", ["video strategy"])[0]
        past_perf = memory_db.performance_memory.query(query_texts=[topic_query], n_results=2)
        past_guidance = ""
        if past_perf and past_perf.get("documents") and past_perf["documents"][0]:
            past_guidance = "Historical High-Performing Patterns:\n" + "\n".join(past_perf["documents"][0]) + "\n\n"
    except Exception:
        past_guidance = ""

    patterns_text = "\n".join(f"{i}: {p}" for i, p in enumerate(patterns))
    return (
        "You are an expert YouTube Content Strategist. Score each of the following extracted "
        "content patterns on their strategic value for a high-retention YouTube video.\n\n"
        f"{past_guidance}"
        f"Patterns:\n{patterns_text}\n\n"
        "For each pattern, score:\n"
        "  - novelty (0-100): How fresh and non-generic is this pattern?\n"
        "  - emotional_strength (0-100): How strongly does it trigger emotion or curiosity?\n"
        "  - applicability (0-100): How broadly can this be applied across video topics?\n\n"
        "Also provide:\n"
        "  - top_topic: A single sentence describing the most compelling video topic derived from these patterns\n"
        "  - top_hooks: The 3 best hook pattern abstractions reworded as actionable guidance\n"
        "  - judge_confidence (0-100): Your confidence in these scores given the quality of input patterns\n\n"
        "Output ONLY valid JSON:\n"
        "{\n"
        '  "scores": {"0": {"novelty": 80, "emotional_strength": 90, "applicability": 75}, ...},\n'
        '  "top_topic": "...",\n'
        '  "top_hooks": ["guidance 1", "guidance 2", "guidance 3"],\n'
        '  "judge_confidence": 85\n'
        "}\n"
        "Output ONLY valid JSON. No commentary."
    )


def _store_top_patterns(patterns_with_scores: List[Dict[str, Any]]) -> None:
    """Writes top-5 scored patterns back to ChromaDB with composite scores."""
    if not patterns_with_scores:
        return
    collection = memory_db.client.get_or_create_collection("research_memory")
    top5 = sorted(patterns_with_scores, key=lambda x: x.get("composite_score", 0), reverse=True)[:5]
    for p in top5:
        pattern_id = f"research_{hashlib.sha256(p['pattern'].encode()).hexdigest()[:16]}"
        try:
            collection.add(
                documents=[p["pattern"]],
                metadatas=[{
                    "pattern_type":    p["type"],
                    "composite_score": p["composite_score"],
                    "novelty":         p.get("novelty", 0),
                    "emotional_strength": p.get("emotional_strength", 0),
                    "applicability":   p.get("applicability", 0),
                }],
                ids=[pattern_id]
            )
        except Exception:
            pass  # Already exists — skip silently


def research_judge_node(state: VideoState) -> VideoState:
    """
    Scores extracted pattern abstractions and produces a unified synopsis_data
    with research_confidence_score.
    """
    report = state.get("research_report")
    transcripts = state.get("transcripts", [])

    if not report:
        logger.warning(
            "No research_report to judge.",
            extra={"division": "Research", "agent": "ResearchJudge"}
        )
        # Provide a minimal fallback synopsis so Creative Division can still run
        state["synopsis_data"] = {"topic": state.get("mode", "AI"), "hooks": [],
                                  "patterns": [], "emotional_triggers": [],
                                  "pain_points": [], "research_confidence_score": 0.0}
        state["research_confidence_score"] = 0.0
        return state

    logger.info(
        "Research Judge scoring patterns...",
        extra={"division": "Research", "agent": "ResearchJudge"}
    )

    # ── Component scores ──────────────────────────────────────────────────────
    transcript_quality = _calculate_transcript_quality(transcripts)
    pattern_agreement  = _calculate_pattern_agreement(report)
    
    # Calculate source volume factor
    n_total = report.get("url_count", 1)
    n_success = report.get("source_count", 0)
    
    s_reliability = (n_success / n_total) if n_total > 0 else 0.0
    s_volume = 1.0 - (0.5 ** n_success)
    s_source = (s_reliability * 0.4) + (s_volume * 0.6)

    prompt = _build_scoring_prompt(report)
    judge_confidence_raw = 0.5  # default if LLM call fails
    top_topic = state.get("mode", "AI tools")
    top_hooks: List[str] = []
    patterns_with_scores: List[Dict[str, Any]] = []

    if prompt:
        try:
            response = llm_client.generate(prompt, json_mode=True)
            if response.startswith("```json"):
                response = response.split("```json")[1].split("```")[0].strip()
            elif response.startswith("```"):
                response = response.split("```")[1].split("```")[0].strip()

            result = json.loads(response)
            scores_map: Dict[str, Dict] = result.get("scores", {})
            top_topic = result.get("top_topic", top_topic)
            top_hooks = result.get("top_hooks", [])
            judge_confidence_raw = result.get("judge_confidence", 50) / 100.0

            # Build pattern list with composite scores for storage
            all_patterns_flat = []
            for key in ["hook_patterns", "storytelling_structures", "emotional_triggers",
                        "cta_patterns", "thumbnail_patterns", "pain_points", "retention_techniques"]:
                for p in report.get(key, []):
                    all_patterns_flat.append({"type": key, "pattern": p})

            for i, p in enumerate(all_patterns_flat[:30]):
                s = scores_map.get(str(i), {})
                composite = (
                    s.get("novelty", 50) * 0.35 +
                    s.get("emotional_strength", 50) * 0.35 +
                    s.get("applicability", 50) * 0.30
                )
                patterns_with_scores.append({**p, **s, "composite_score": composite})

            state["research_score"] = (
                sum(p["composite_score"] for p in patterns_with_scores) / len(patterns_with_scores)
                if patterns_with_scores else 0.0
            )

            logger.info(
                f"Research Judge complete. Topic: '{top_topic}'. Score: {state['research_score']:.1f}",
                extra={"division": "Research", "agent": "ResearchJudge"}
            )

        except Exception as e:
            logger.error(
                f"Research Judge LLM scoring failed: {e}",
                extra={"division": "Research", "agent": "ResearchJudge"}
            )

    # ── research_confidence_score ─────────────────────────────────────────────
    # Weighted composite per Phase 3 Architecture:
    # C_research = (Q_avg * 0.20) + (S_source * 0.30) + (P_agreement * 0.25) + (C_judge * 0.25)
    confidence = (
        transcript_quality * 0.20 +
        s_source           * 0.30 +
        pattern_agreement  * 0.25 +
        judge_confidence_raw * 0.25
    )
    state["research_confidence_score"] = round(confidence, 3)

    # ── Unified synopsis_data (same schema as Autonomous Mode) ────────────────
    state["synopsis_data"] = {
        "topic":                    top_topic,
        "hooks":                    top_hooks,
        "patterns":                 report.get("storytelling_structures", []),
        "emotional_triggers":       report.get("emotional_triggers", []),
        "pain_points":              report.get("pain_points", []),
        "research_confidence_score": state["research_confidence_score"],
    }

    logger.info(
        f"synopsis_data built. research_confidence_score={state['research_confidence_score']:.3f}",
        extra={"division": "Research", "agent": "ResearchJudge"}
    )

    # ── Store top patterns with scores in ChromaDB ────────────────────────────
    _store_top_patterns(patterns_with_scores)

    return state
