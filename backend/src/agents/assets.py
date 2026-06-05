"""
assets.py - Asset Generator Node
Runs TTS and image generation in parallel threads, then fetches BGM.
"""
import uuid
import concurrent.futures
from src.state_schema import VideoState, RenderStatus
from src.utils.tts_engine import batch_generate_audio
from src.utils.image_generator import batch_generate_images, generate_thumbnail
from src.utils.bgm_fetcher import fetch_bgm


def asset_generator_node(state: VideoState) -> VideoState:
    """Agent 3: Generate TTS audio + images in parallel, then assemble assets."""
    print("[Asset Generator] starting...")
    state["render_status"] = RenderStatus.GENERATING_ASSETS

    try:
        scenes = state["script_scenes"]
        audio_scripts = [{"text": s["voiceover_script"]} for s in scenes]
        image_prompts = [s["visual_generation_prompt"] for s in scenes]

        # -- Parallel TTS + Images -----------------------------------------
        # Note: image generation uses the GPU which is inherently sequential
        # inside batch_generate_images, but TTS runs on CPU - run them in
        # separate threads so they overlap.
        print(f"[Asset Generator] Launching parallel TTS + image generation for {len(scenes)} scenes...")

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
            tts_future = executor.submit(batch_generate_audio, audio_scripts)
            img_future = executor.submit(batch_generate_images, image_prompts)

            audio_paths = tts_future.result()
            image_results = img_future.result()

        # -- Assign results back to scenes ---------------------------------
        for idx, scene in enumerate(scenes):
            scene["audio_file_path"] = audio_paths[idx] if idx < len(audio_paths) else None

            if idx < len(image_results) and image_results[idx]:
                scene["image_file_path"] = image_results[idx]["path"]
                scene["image_source"] = image_results[idx]["source"]
                scene["image_latency"] = image_results[idx].get("latency", 0)
            else:
                scene["image_file_path"] = None
                scene["image_source"] = "none"
                scene["image_latency"] = 0

        # -- Thumbnail -----------------------------------------------------
        if state.get("selected_thumbnail"):
            t_prompt = state["selected_thumbnail"]["content"]
            session_id = state.get("session_id") or str(uuid.uuid4())
            t_result = generate_thumbnail(t_prompt, session_id)
            state["thumbnail_path"] = t_result["path"]

        # -- BGM -----------------------------------------------------------
        state["background_music_path"] = fetch_bgm(mood="viral")

        state["script_scenes"] = scenes
        state["render_status"] = RenderStatus.ASSEMBLING
        print("[Asset Generator] all assets ready OK")

    except Exception as exc:
        state["error_logs"].append(f"Asset Generator Error: {str(exc)}")
        state["render_status"] = RenderStatus.FAILED

    return state
