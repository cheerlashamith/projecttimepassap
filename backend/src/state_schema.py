from typing import List, Dict, Optional, Any
from typing_extensions import TypedDict
from enum import Enum
from src.core.scoring import CandidateScore, PerformanceMemoryScore

class RenderStatus(str, Enum):
    """Pipeline execution status tracking"""
    PENDING = "pending"
    EXTRACTING = "extracting"
    SCRIPTING = "scripting"
    JUDGING = "judging"
    HITL_PAUSED = "hitl_paused"
    GENERATING_ASSETS = "generating_assets"
    ASSEMBLING = "assembling"
    PUBLISHING = "publishing"
    COMPLETED = "completed"
    FAILED = "failed"
    RECOVERING = "recovering"

class SceneData(TypedDict):
    """Individual video scene structure"""
    scene_index: int
    start_time_seconds: float
    end_time_seconds: float
    voiceover_script: str
    visual_generation_prompt: str
    subtitle_animation_style: str
    audio_file_path: Optional[str]
    image_file_path: Optional[str]

class CandidateVariant(TypedDict):
    """Structure for multi-candidate generation"""
    id: str
    content: Any
    score: Optional[CandidateScore]

class VideoState(TypedDict):
    """
    Complete state object - the single source of truth
    passed between all LangGraph nodes.
    """
    # User inputs
    mode: str
    youtube_urls: List[str]          # 1-20 URLs for Research Mode; empty for Autonomous Mode
    target_duration_seconds: int
    script_style: str

    # AVPMAS V2 Multi-Candidate Arrays
    candidate_hooks: List[CandidateVariant]
    candidate_titles: List[CandidateVariant]
    candidate_scripts: List[CandidateVariant]
    candidate_thumbnails: List[CandidateVariant]

    # Research Mode — Multi-URL extraction results
    transcripts: List[Dict[str, Any]]           # [{url, raw_text, word_count, status, error}]
    research_report: Optional[Dict[str, Any]]   # Synthesizer output (patterns, triggers, etc.)
    research_score: Optional[float]             # Research Judge composite quality score (0-100)
    research_confidence_score: Optional[float]  # Confidence: transcript quality × source count × pattern agreement

    # Autonomous Mode — Trend Intelligence Division
    raw_transcript: Optional[str]               # Kept for internal use by synthesizer single-URL path
    synopsis_data: Optional[Dict[str, Any]]     # Unified output (all modes converge here)
    top_opportunities: List[Dict[str, Any]]

    # Selected outputs after Judging
    selected_hook: Optional[CandidateVariant]
    selected_script: Optional[CandidateVariant]
    selected_thumbnail: Optional[CandidateVariant]
    script_scenes: List[SceneData]
    seo_title: Optional[str]
    seo_description: Optional[str]
    seo_tags: List[str]

    # Agent 3: Asset Generator
    background_music_path: Optional[str]

    # Agent 4: Video Assembly
    final_video_path: Optional[str]
    thumbnail_path: Optional[str]

    # Agent 5 / Publishing Division
    youtube_video_id: Optional[str]

    # System metadata & V2 Management
    render_status: RenderStatus
    active_division: str
    error_logs: List[str]
    error_classification: Optional[str]
    retry_count: int
    session_id: Optional[str]
    performance_metrics: Optional[PerformanceMemoryScore]
    qa_score: Optional[float]
    qa_penalties: List[str]

def new_state(mode: str, youtube_urls: List[str], duration: int, style: str) -> VideoState:
    return {
        "mode": mode,
        "youtube_urls": youtube_urls,
        "target_duration_seconds": duration,
        "script_style": style,
        "candidate_hooks": [],
        "candidate_titles": [],
        "candidate_scripts": [],
        "candidate_thumbnails": [],
        "transcripts": [],
        "research_report": None,
        "research_score": None,
        "research_confidence_score": None,
        "raw_transcript": None,
        "synopsis_data": None,
        "top_opportunities": [],
        "selected_hook": None,
        "selected_script": None,
        "selected_thumbnail": None,
        "script_scenes": [],
        "seo_title": None,
        "seo_description": None,
        "seo_tags": [],
        "background_music_path": None,
        "final_video_path": None,
        "thumbnail_path": None,
        "youtube_video_id": None,
        "render_status": RenderStatus.PENDING,
        "active_division": "CEO",
        "error_logs": [],
        "error_classification": None,
        "retry_count": 0,
        "session_id": None,
        "performance_metrics": None,
        "qa_score": None,
        "qa_penalties": []
    }
