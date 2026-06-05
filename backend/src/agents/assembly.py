from src.state_schema import VideoState, RenderStatus
from src.utils.video_assembler import assemble_video

def assembly_editor_node(state: VideoState) -> VideoState:
    """Agent 4: Assemble video from all assets."""
    print("[Assembly Editor] starting...")
    if state.get("render_status") == RenderStatus.FAILED:
        print("[Assembly Editor] Skipping due to prior failure.")
        return state
        
    try:
        scenes_data = []
        for scene in state["script_scenes"]:
            scenes_data.append({
                "image_file_path": scene.get("image_file_path"),
                "audio_file_path": scene.get("audio_file_path"),
                "subtitle_text": scene.get("voiceover_script", ""),
                "subtitle_style": scene.get("subtitle_animation_style", "fade"),
                "start_time": scene.get("start_time_seconds", 0),
                "end_time": scene.get("end_time_seconds", 5),
            })
        
        video_path = assemble_video(
            scenes=scenes_data,
            background_music_path=state.get("background_music_path"),
            output_filename=f"video_{state.get('session_id', 'default')}.mp4"
        )
        
        state["final_video_path"] = video_path
        state["render_status"] = RenderStatus.COMPLETED
        print("[Assembly Editor] assembled!")
    except Exception as e:
        state["error_logs"].append(f"Assembly Agent Error: {str(e)}")
        state["render_status"] = RenderStatus.FAILED
        
    return state
