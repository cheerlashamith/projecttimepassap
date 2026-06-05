from src.state_schema import VideoState, RenderStatus
from src.utils.llm_client import generate_script

def scriptwriter_node(state: VideoState) -> VideoState:
    """Agent 2: Generate detailed scene-by-scene script."""
    print("[Scriptwriter Agent] starting...")
    
    try:
        script_data = generate_script(
            synopsis=state["synopsis_data"],
            style=state["script_style"],
            duration_seconds=state["target_duration_seconds"]
        )
        
        state["script_scenes"] = script_data.get("scenes", [])
        state["seo_title"] = script_data.get("title_suggestion")
        state["seo_description"] = script_data.get("video_description")
        state["seo_tags"] = script_data.get("seo_tags", [])
        
        # Inject thumbnail prompt
        t_prompt = script_data.get("thumbnail_prompt", state["seo_title"])
        state["candidate_thumbnails"] = [{"id": "t1", "content": t_prompt, "score": None}]
        state["selected_thumbnail"] = state["candidate_thumbnails"][0]
        
        state["render_status"] = RenderStatus.HITL_PAUSED
        
        print("[Scriptwriter Agent] generated! Pausing for human review...")
    except Exception as e:
        state["error_logs"].append(f"Scriptwriter Agent Error: {str(e)}")
        state["render_status"] = RenderStatus.FAILED
        
    return state
