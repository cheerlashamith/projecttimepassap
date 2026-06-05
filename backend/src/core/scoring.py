from pydantic import BaseModel, Field

class CandidateScore(BaseModel):
    """
    Deterministic scoring framework used by the Judge Agents 
    to evaluate generated candidates (Hooks, Titles, Scripts, Thumbnails).
    """
    virality: float = Field(0.0, description="Score from 0-100 indicating viral potential and trend alignment.", ge=0.0, le=100.0)
    retention: float = Field(0.0, description="Score from 0-100 predicting viewer retention and pacing.", ge=0.0, le=100.0)
    ctr: float = Field(0.0, description="Score from 0-100 predicting Click-Through Rate (Curiosity + Clarity).", ge=0.0, le=100.0)
    engagement: float = Field(0.0, description="Score from 0-100 predicting likes, comments, and shares.", ge=0.0, le=100.0)
    
    @property
    def final_score(self) -> float:
        """Weighted average for final decision making."""
        return (self.virality * 0.3) + (self.retention * 0.4) + (self.ctr * 0.2) + (self.engagement * 0.1)

class PerformanceMemoryScore(BaseModel):
    """
    Real-world performance score collected from Analytics (YouTube/TikTok)
    post-publishing, used to train future prompts.
    """
    actual_ctr: float
    actual_retention_rate: float
    actual_views: int
    actual_watch_time_hours: float
    
    @property
    def learning_score(self) -> float:
        """Determines how heavily this video's memory should influence future generations."""
        return (self.actual_ctr * 100 * 0.4) + (self.actual_retention_rate * 100 * 0.6)
