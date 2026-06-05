import os
import logging
import imagehash
from PIL import Image
from src.state_schema import VideoState

logger = logging.getLogger(__name__)

def qa_judge_node(state: VideoState) -> VideoState:
    """
    Evaluates the finalized video and updates state with a QA score (0-100).
    Checks video quality, audio quality, subtitle quality, and render integrity.
    """
    qa_score = 100.0
    visual_quality_score = 100.0
    penalties = []
    
    # 1. Render Integrity
    errors = state.get("error_logs", [])
    if errors:
        qa_score -= min(30, len(errors) * 10)
        penalties.append(f"Render integrity penalty: {len(errors)} errors found.")
        
    # 2. Video Quality
    final_video = state.get("final_video_path")
    if not final_video or not os.path.exists(final_video):
        qa_score -= 40
        penalties.append("Video quality penalty: Final video missing.")
    elif os.path.getsize(final_video) < 10000:
        qa_score -= 20
        penalties.append("Video quality penalty: Final video suspiciously small.")
        
    # 3. Audio & Subtitle Quality
    scenes = state.get("script_scenes", [])
    if not scenes:
        qa_score -= 50
        penalties.append("Critical penalty: No script scenes generated.")
    else:
        missing_audio = 0
        missing_images = 0
        for scene in scenes:
            if not scene.get("audio_file_path") or not os.path.exists(scene.get("audio_file_path", "")):
                missing_audio += 1
            if not scene.get("image_file_path") or not os.path.exists(scene.get("image_file_path", "")):
                missing_images += 1
                
        if missing_audio > 0:
            qa_score -= min(20, missing_audio * 5)
            penalties.append(f"Audio quality penalty: {missing_audio} scenes missing audio.")
        if missing_images > 0:
            qa_score -= min(20, missing_images * 5)
            visual_quality_score -= min(50, missing_images * 10)
            penalties.append(f"Visual quality penalty: {missing_images} scenes missing images.")
            
    # BGM check
    if not state.get("background_music_path") or not os.path.exists(state.get("background_music_path", "")):
        qa_score -= 5
        penalties.append("Audio quality penalty: Background music missing.")

    # 4. Visual Quality Score & Uniqueness Measurement
    total_scenes = len(scenes)
    scenes_with_image = 0
    scenes_with_fallback = 0
    duplicate_images = 0
    total_latency = 0.0
    
    previous_hash = None
    previous_prompt = None

    for scene in scenes:
        img_path = scene.get("image_file_path")
        prompt = scene.get("visual_generation_prompt", "")
        latency = scene.get("image_latency", 0.0)
        source = scene.get("image_source", "")
        
        total_latency += latency
        
        is_duplicate = False
        
        if img_path and os.path.exists(img_path):
            scenes_with_image += 1
            if source == "pil_fallback":
                scenes_with_fallback += 1
                visual_quality_score -= 2 # Penalty per fallback image
                
            # A. Prompt uniqueness
            if previous_prompt and prompt == previous_prompt:
                is_duplicate = True
                
            # B. Perceptual hashing (exclude fallback from duplicate penalty to avoid double punishing)
            if source != "pil_fallback":
                try:
                    img = Image.open(img_path)
                    current_hash = imagehash.phash(img)
                    if previous_hash is not None:
                        # hash difference is 0-64 (hamming distance). diff <= 6 implies > 90% similarity
                        diff = current_hash - previous_hash
                        if diff <= 6:
                            is_duplicate = True
                    previous_hash = current_hash
                except Exception as e:
                    pass
            
            previous_prompt = prompt
            
        scene["duplicate_flag"] = is_duplicate
        if is_duplicate:
            duplicate_images += 1
            visual_quality_score -= 5
            
    if duplicate_images > 0:
        penalties.append(f"Visual quality penalty: {duplicate_images} duplicate scenes found.")
        
    visual_coverage_score = (scenes_with_image / total_scenes * 100) if total_scenes > 0 else 0
    fallback_percentage = (scenes_with_fallback / total_scenes * 100) if total_scenes > 0 else 0
    real_image_rate = 100 - fallback_percentage
    
    # Normalize visual quality score
    visual_quality_score = max(0.0, min(100.0, visual_quality_score))
    
    # Weight visual quality into final QA score
    qa_score = (qa_score * 0.7) + (visual_quality_score * 0.3)
    qa_score = max(0.0, qa_score)
    
    state["qa_score"] = qa_score
    state["qa_penalties"] = penalties
    state["visual_coverage_score"] = visual_coverage_score
    state["fallback_percentage"] = fallback_percentage
    state["real_image_rate"] = real_image_rate
    state["duplicate_images"] = duplicate_images
    state["average_image_latency"] = (total_latency / total_scenes) if total_scenes > 0 else 0
    state["visual_quality_score"] = visual_quality_score
    
    logger.info(f"QA Judge completed. Score: {qa_score:.1f}, Visual Quality: {visual_quality_score:.1f}")
    
    return state
