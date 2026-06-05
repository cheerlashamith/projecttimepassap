from langgraph.graph import StateGraph, END
from src.state_schema import VideoState

from src.divisions.ceo_agent import ceo_agent_node

# Research Mode Pipeline
from src.divisions.research_division import multi_url_extractor_node
from src.divisions.research_synthesizer import research_synthesizer_node
from src.judges.research_judge import research_judge_node

# Autonomous Mode Pipeline
from src.divisions.intelligence_division import collect_trends
from src.judges.trend_judge import trend_judge_node

# Creative Division (shared by both modes)
from src.divisions.creative_division import generate_hooks, generate_scripts, generate_thumbnails, generate_scene_breakdown

# Quality Engine Judges (shared by both modes)
from src.judges.hook_judge import hook_judge_node
from src.judges.script_judge import script_judge_node
from src.judges.thumbnail_judge import thumbnail_judge_node

# Media Division
from src.agents.assets import asset_generator_node
from src.agents.assembly import assembly_editor_node

from langgraph.checkpoint.sqlite import SqliteSaver
import sqlite3


def build_graph():
    """
    AVPMAS V3: Two-Mode LangGraph State Machine.

    Research Mode:   youtube_urls non-empty → Extractor → Synthesizer → Research Judge
    Autonomous Mode: youtube_urls empty     → Trend Intel → Trend Judge

    Both modes converge at generate_hooks with an identical synopsis_data structure.
    """
    workflow = StateGraph(VideoState)

    # ── Entry ─────────────────────────────────────────────────────────────────
    workflow.add_node("ceo_routing", ceo_agent_node)

    # ── Research Mode Nodes ───────────────────────────────────────────────────
    workflow.add_node("multi_url_extractor",  multi_url_extractor_node)
    workflow.add_node("research_synthesizer", research_synthesizer_node)
    workflow.add_node("research_judge",       research_judge_node)

    # ── Autonomous Mode Nodes ─────────────────────────────────────────────────
    workflow.add_node("collect_trends", collect_trends)
    workflow.add_node("trend_judge",    trend_judge_node)

    # ── Creative Division (shared) ────────────────────────────────────────────
    workflow.add_node("generate_hooks",      generate_hooks)
    workflow.add_node("generate_scripts",    generate_scripts)
    workflow.add_node("generate_thumbnails", generate_thumbnails)

    # ── Quality Engine Judges (shared) ────────────────────────────────────────
    workflow.add_node("hook_judge",      hook_judge_node)
    workflow.add_node("script_judge",    script_judge_node)
    workflow.add_node("thumbnail_judge", thumbnail_judge_node)
    workflow.add_node("generate_scene_breakdown", generate_scene_breakdown)

    # ── Media Division ────────────────────────────────────────────────────────
    workflow.add_node("generate_assets", asset_generator_node)
    workflow.add_node("assemble_video", assembly_editor_node)

    # ── CEO Two-Mode Conditional Routing ──────────────────────────────────────
    workflow.set_entry_point("ceo_routing")

    def route_from_ceo(state: VideoState) -> str:
        return "research" if state.get("youtube_urls") else "intelligence"

    workflow.add_conditional_edges(
        "ceo_routing",
        route_from_ceo,
        {
            "research":     "multi_url_extractor",
            "intelligence": "collect_trends",
        }
    )

    # ── Research Mode Pipeline ────────────────────────────────────────────────
    workflow.add_edge("multi_url_extractor",  "research_synthesizer")
    workflow.add_edge("research_synthesizer", "research_judge")
    workflow.add_edge("research_judge",       "generate_hooks")

    # ── Autonomous Mode Pipeline ──────────────────────────────────────────────
    workflow.add_edge("collect_trends", "trend_judge")
    workflow.add_edge("trend_judge",    "generate_hooks")

    # ── Common Quality Engine Pipeline (FAST MODE - Judges Bypassed) ──────────
    workflow.add_edge("generate_hooks",      "generate_scripts")
    workflow.add_edge("generate_scripts",    "generate_thumbnails")
    workflow.add_edge("generate_thumbnails", "generate_scene_breakdown")
    workflow.add_edge("generate_scene_breakdown", "generate_assets")
    workflow.add_edge("generate_assets", "assemble_video")
    workflow.add_edge("assemble_video", END)

    # ── Checkpoint Store ──────────────────────────────────────────────────────
    conn   = sqlite3.connect("checkpoints.sqlite", check_same_thread=False)
    memory = SqliteSaver(conn)
    app    = workflow.compile(checkpointer=memory)

    return app
