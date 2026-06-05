import os
import uuid
import json
import subprocess
from src.state_schema import new_state, RenderStatus
from src.agents.assets import asset_generator_node
from src.agents.assembly import assembly_editor_node
from src.agents.publisher import publisher_node

def generate_proof_video():
    print("Generating proof of concept video...")
    
    session_id = str(uuid.uuid4())
    state = new_state("autonomous", [], 15, "informative")
    state["session_id"] = session_id
    
    # Mock script scenes
    state["script_scenes"] = [
        {
            "scene_index": 0,
            "start_time_seconds": 0.0,
            "end_time_seconds": 5.0,
            "voiceover_script": "Welcome to AVPMAS Phase three. The video rendering pipeline is now fully operational.",
            "visual_generation_prompt": "A futuristic glowing artificial intelligence core with blue light.",
            "subtitle_animation_style": "default"
        },
        {
            "scene_index": 1,
            "start_time_seconds": 5.0,
            "end_time_seconds": 10.0,
            "voiceover_script": "This proves that subtitles, voiceover, images, and background music mix successfully.",
            "visual_generation_prompt": "A modern video editing timeline with glowing audio waves.",
            "subtitle_animation_style": "default"
        }
    ]
    
    state["seo_title"] = "Proof of Concept Output"
    state["seo_description"] = "Rendered directly for validation."
    state["seo_tags"] = ["test"]
    
    state = asset_generator_node(state)
    state = assembly_editor_node(state)
    state = publisher_node(state)
    
    video_path = state.get("final_video_path")
    print(f"\nFinal Video Path: {video_path}")
    print(f"Error Logs: {state.get('error_logs')}")
    
    if video_path and os.path.exists(video_path):
        size = os.path.getsize(video_path)
        print(f"File Size: {size} bytes")
        
        # FFprobe check
        cmd = [
            "ffprobe", "-v", "error", "-show_entries",
            "format=duration", "-of",
            "default=noprint_wrappers=1:nokey=1", video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        print(f"Duration: {result.stdout.strip()} seconds")
    else:
        print("Video generation failed or file not found.")

if __name__ == "__main__":
    generate_proof_video()
