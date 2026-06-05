"""
src/core/scene_schema.py

Pydantic models for strict validated scene generation.
Short-form focus: 30-60 seconds, 6-12 scenes, 9:16 vertical.
"""
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class SceneModel(BaseModel):
    """A single validated video scene."""
    scene_index: int = Field(ge=0, description="Zero-based scene index")
    voiceover_script: str = Field(min_length=10, description="Spoken text for TTS")
    visual_generation_prompt: str = Field(min_length=15, description="Prompt for image generation")
    subtitle_animation_style: str = Field(default="fade", description="Subtitle animation: fade, slide, pop")
    start_time_seconds: float = Field(default=0.0, ge=0.0)
    end_time_seconds: float = Field(default=5.0, ge=0.0)
    source: Optional[str] = Field(default="llm", description="'llm', 'repaired', or 'splitter_fallback'")

    @field_validator("voiceover_script")
    @classmethod
    def must_have_words(cls, v: str) -> str:
        words = v.strip().split()
        if len(words) < 3:
            # Pad rather than crash — minimum viable spoken line
            v = v.strip() + " is happening now."
        return v.strip()

    @field_validator("visual_generation_prompt")
    @classmethod
    def must_describe_image(cls, v: str) -> str:
        words = v.strip().split()
        if len(words) < 4:
            # Pad with a safe visual description
            v = v.strip() + " cinematic vertical shot, vivid colors."
        return v.strip()

    @field_validator("subtitle_animation_style")
    @classmethod
    def valid_style(cls, v: str) -> str:
        allowed = {"fade", "slide", "pop", "default", "typewriter", "zoom"}
        cleaned = v.lower().strip()
        return cleaned if cleaned in allowed else "fade"

    def duration(self) -> float:
        return max(0.0, self.end_time_seconds - self.start_time_seconds)


class SceneListModel(BaseModel):
    """A validated list of scenes for a short-form video."""
    scenes: List[SceneModel] = Field(min_length=1, description="List of scenes (6-12 for short-form)")

    @field_validator("scenes")
    @classmethod
    def assign_timing(cls, scenes: List[SceneModel]) -> List[SceneModel]:
        """Auto-assign timing if all times are 0."""
        all_zero = all(s.start_time_seconds == 0.0 and s.end_time_seconds == 0.0 for s in scenes)
        if all_zero and len(scenes) > 0:
            duration_per_scene = 5.0  # default 5s per scene
            for i, scene in enumerate(scenes):
                scene.start_time_seconds = round(i * duration_per_scene, 2)
                scene.end_time_seconds = round((i + 1) * duration_per_scene, 2)
        return scenes

    def to_state_format(self) -> list:
        """Converts to the VideoState script_scenes list format."""
        return [
            {
                "scene_index": s.scene_index,
                "start_time_seconds": s.start_time_seconds,
                "end_time_seconds": s.end_time_seconds,
                "voiceover_script": s.voiceover_script,
                "visual_generation_prompt": s.visual_generation_prompt,
                "subtitle_animation_style": s.subtitle_animation_style,
                "audio_file_path": None,
                "image_file_path": None,
                "image_source": None,
                "image_latency": 0.0,
                "duplicate_flag": False,
                "start_time": s.start_time_seconds,
                "end_time": s.end_time_seconds,
                "source": s.source or "llm",
            }
            for s in self.scenes
        ]
