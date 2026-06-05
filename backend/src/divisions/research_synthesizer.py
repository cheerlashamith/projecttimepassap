"""
Research Synthesizer Node

Analyzes all successfully extracted transcripts and produces a research_report
containing pattern abstractions (NOT raw transcript content). Adapts analysis
depth based on URL count:

  1 URL     → deep full-transcript analysis (up to 12,000 chars)
  2–5 URLs  → aggregated analysis (12,000 ÷ N chars per transcript)
  6–20 URLs → pattern-only mode (600 chars per transcript, keyword pass first)

All patterns stored in ChromaDB research_memory as abstractions (no raw content).
"""
import json
import hashlib
from typing import List, Dict, Any, Optional
from src.state_schema import VideoState
from src.core.llm_provider import llm_client
from src.core.observability import logger
from src.memory.vector_store import memory_db

# Max total characters passed to LLM regardless of URL count
MAX_TOTAL_CHARS = 12_000
# Hard cap per transcript in pattern-only mode (6+ URLs)
PATTERN_MODE_CAP = 600


def _budget_per_transcript(n: int) -> int:
    """Returns character budget per transcript based on URL count."""
    if n == 1:
        return MAX_TOTAL_CHARS
    elif n <= 5:
        return MAX_TOTAL_CHARS // n
    else:
        return PATTERN_MODE_CAP


def _build_transcript_block(transcripts: List[Dict[str, Any]]) -> str:
    """Builds the combined transcript section for the LLM prompt."""
    successful = [t for t in transcripts if t["status"] == "success" and t["raw_text"]]
    n = len(successful)
    budget = _budget_per_transcript(n)

    blocks = []
    for i, t in enumerate(successful):
        excerpt = t["raw_text"][:budget]
        block = (
            f"--- VIDEO {i + 1} ---\n"
            f"URL: {t['url']}\n"
            f"Excerpt ({len(excerpt)} chars of {t['word_count']} words):\n"
            f"{excerpt}\n"
        )
        blocks.append(block)

    return "\n".join(blocks)


def _store_patterns_to_memory(patterns: Dict[str, List[str]], source_count: int, url_count: int) -> None:
    """
    Stores extracted pattern abstractions in ChromaDB research_memory.
    Stores the PATTERN TEXT only — never raw transcript content.
    Uses SHA256 hash of pattern text as stable ID to prevent duplicates.
    """
    collection = memory_db.client.get_or_create_collection("research_memory")

    pattern_type_map = {
        "hook_patterns":          "hook",
        "title_patterns":         "title",
        "storytelling_structures": "storytelling",
        "emotional_triggers":     "trigger",
        "cta_patterns":           "cta",
        "thumbnail_patterns":     "thumbnail",
        "pain_points":            "pain_point",
        "retention_techniques":   "retention",
    }

    for field, pattern_type in pattern_type_map.items():
        for pattern in patterns.get(field, []):
            if not pattern or not pattern.strip():
                continue
            pattern_id = f"research_{hashlib.sha256(pattern.encode()).hexdigest()[:16]}"
            try:
                collection.add(
                    documents=[pattern],
                    metadatas=[{
                        "pattern_type": pattern_type,
                        "source_count": source_count,
                        "url_count": url_count,
                    }],
                    ids=[pattern_id]
                )
            except Exception:
                # ID already exists — silently skip (pattern already stored)
                pass


def research_synthesizer_node(state: VideoState) -> VideoState:
    """
    Synthesizes pattern abstractions from all transcripts.
    Writes research_report to state and stores patterns in ChromaDB.
    """
    transcripts = state.get("transcripts", [])
    successful = [t for t in transcripts if t["status"] == "success"]
    url_count = len(state.get("youtube_urls", []))

    if not successful:
        logger.warning(
            "No successful transcripts available for synthesis.",
            extra={"division": "Research", "agent": "Synthesizer"}
        )
        return state

    logger.info(
        f"Research Synthesizer analyzing {len(successful)} transcript(s) from {url_count} URL(s).",
        extra={"division": "Research", "agent": "Synthesizer"}
    )

    transcript_block = _build_transcript_block(transcripts)

    prompt = (
        "You are an expert YouTube Content Strategist. Analyze the following video transcripts "
        "and extract ONLY abstract patterns — not raw content. Focus on structural, emotional, "
        "and rhetorical techniques that repeat across creators.\n\n"
        f"{transcript_block}\n\n"
        "Extract and return ONLY a JSON object with these exact keys. "
        "Each value is a list of short, abstract pattern descriptions (not quotes from the transcripts):\n"
        "{\n"
        '  "hook_patterns":           ["pattern desc", ...],\n'
        '  "title_patterns":          ["pattern desc", ...],\n'
        '  "storytelling_structures": ["pattern desc", ...],\n'
        '  "emotional_triggers":      ["trigger name", ...],\n'
        '  "cta_patterns":            ["pattern desc", ...],\n'
        '  "thumbnail_patterns":      ["visual pattern desc", ...],\n'
        '  "pain_points":             ["pain point desc", ...],\n'
        '  "retention_techniques":    ["technique desc", ...],\n'
        '  "recurring_themes":        ["theme desc", ...]\n'
        "}\n"
        "Output ONLY valid JSON. No commentary."
    )

    try:
        response = llm_client.generate(prompt, json_mode=True)
        if response.startswith("```json"):
            response = response.split("```json")[1].split("```")[0].strip()
        elif response.startswith("```"):
            response = response.split("```")[1].split("```")[0].strip()

        report: Dict[str, Any] = json.loads(response)
        report["source_count"] = len(successful)
        report["url_count"] = url_count

        state["research_report"] = report
        logger.info(
            f"Synthesis complete. Extracted {sum(len(v) for v in report.values() if isinstance(v, list))} patterns.",
            extra={"division": "Research", "agent": "Synthesizer"}
        )

        # Store pattern abstractions in ChromaDB (never raw transcript text)
        _store_patterns_to_memory(report, source_count=len(successful), url_count=url_count)

    except Exception as e:
        logger.error(
            f"Research Synthesizer failed: {e}",
            extra={"division": "Research", "agent": "Synthesizer"}
        )
        # Minimal fallback: pass through so Research Judge can still attempt scoring
        state["research_report"] = {
            "hook_patterns": [],
            "storytelling_structures": [],
            "emotional_triggers": [],
            "cta_patterns": [],
            "thumbnail_patterns": [],
            "pain_points": [],
            "retention_techniques": [],
            "recurring_themes": [],
            "source_count": len(successful),
            "url_count": url_count,
        }

    return state
