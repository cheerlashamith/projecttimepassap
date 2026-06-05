from src.state_schema import VideoState, RenderStatus
from src.utils.youtube_publisher import upload_video
import hashlib
from src.memory.vector_store import memory_db
from src.judges.qa_judge import qa_judge_node

def _simulate_performance_metrics(state: VideoState) -> dict:
    # Analytics Collector: Simulate publishing performance metrics based on script quality
    # In production, this would poll the YouTube API
    return {
        "views": 15000,
        "retention_rate": 0.65,
        "ctr": 0.08,
        "likes": 1200
    }

def _store_feedback_loop(state: VideoState, metrics: dict):
    # Feedback Loop & ChromaDB Memory Update
    # Store: Winning hook, Winning script, Winning thumbnail, Performance metrics
    perf_col = memory_db.client.get_or_create_collection("performance_memory")
    
    # Generate unique ID for this video's performance record
    video_id = state.get("youtube_video_id", f"simulated_{hashlib.md5(state['seo_title'].encode()).hexdigest()[:8]}")
    
    hook = (state.get("selected_hook") or {}).get("content", "No hook")
    script = (state.get("selected_script") or {}).get("content", "No script")
    thumb = (state.get("selected_thumbnail") or {}).get("content", "No thumbnail")
    
    perf_col.add(
        documents=[f"Hook: {hook}\nScript: {script}\nThumbnail: {thumb}"],
        metadatas=[{
            "video_id": video_id,
            "views": metrics.get("views", 0),
            "retention_rate": metrics.get("retention_rate", 0.0),
            "ctr": metrics.get("ctr", 0.0),
            "likes": metrics.get("likes", 0)
        }],
        ids=[f"perf_{video_id}"]
    )
    
    # Store only abstractions and patterns in research_memory (which might already be done by Research Judge)
    # Ensure we DO NOT store raw_transcript
    if "raw_transcript" in state:
        # We can clear it from state to ensure it doesn't propagate further or get stored
        state["raw_transcript"] = None
        
def publisher_node(state: VideoState) -> VideoState:
    """Agent 5: Simulates the final Publishing step and feedback loop."""
    print("[Publisher Agent] starting...")
    state["render_status"] = RenderStatus.PUBLISHING
    
    # QA Check
    state = qa_judge_node(state)
    
    if state.get("qa_score", 0) < 50:
        state["error_logs"].append(f"QA Failed with score {state.get('qa_score')}. Penalties: {state.get('qa_penalties')}")
        state["render_status"] = RenderStatus.FAILED
        return state

    video_path = state.get("final_video_path")
    if not video_path:
        state["error_logs"].append("Publisher Error: No video path found.")
        state["render_status"] = RenderStatus.FAILED
        return state
        
    try:
        # Publish
        result = upload_video(
            video_path=state["final_video_path"],
            title=state["seo_title"],
            description=state["seo_description"],
            tags=state["seo_tags"],
            privacy_status="unlisted"
        )
        
        state["youtube_video_id"] = result.get("video_id")
        print(f"[Publisher Agent] Published: {result.get('watch_url')}")
        
        # Analytics Collector & Feedback Loop
        metrics = _simulate_performance_metrics(state)
        state["performance_metrics"] = metrics
        _store_feedback_loop(state, metrics)
        
        state["render_status"] = RenderStatus.COMPLETED
    except Exception as e:
        state["error_logs"].append(f"Publisher Agent Error: {str(e)}")
        state["render_status"] = RenderStatus.FAILED
        
    return state
