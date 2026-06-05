import os
import json
import random
from src.state_schema import VideoState
from src.agents.assets import asset_generator_node

# 10 Mock topics
TOPICS = [
    "Why AI will change every job in the next 5 years",
    "The psychology of procrastination and how to beat it",
    "How to learn any skill 10x faster using science",
    "Why most people never achieve financial freedom",
    "The hidden cost of social media on your productivity",
    "How to build muscle with just 30 minutes a day",
    "Why sleep is the secret weapon of top performers",
    "The one habit that separates successful people",
    "How to start a side business with zero capital",
    "Why the future of work belongs to generalists"
]

def run_test():
    report_lines = ["# Visual Coverage Report\n"]
    
    total_coverage = 0
    total_fallback = 0
    
    best_video = None
    worst_video = None
    best_score = -1
    worst_score = 101

    for i, topic in enumerate(TOPICS):
        print(f"\n--- Testing Video {i+1}/10: {topic} ---")
        
        mock_scenes = []
        for s in range(5):
            mock_scenes.append({
                "scene_index": s,
                "voiceover_script": f"This is scene {s} for {topic}. Testing visual continuity and coverage.",
                "visual_generation_prompt": f"A cinematic visual for {topic} scene {s}",
                "start_time": s * 5.0,
                "end_time": (s + 1) * 5.0
            })
            
        state: VideoState = {
            "topic": topic,
            "script_scenes": mock_scenes,
            "error_logs": [],
            "qa_score": 100.0,
            "background_music_path": "tmp/avpmas_assets/mock_bgm.mp3"
        }
        
        # Mock TTS to return instant paths
        import src.utils.tts_engine as tts
        tts.batch_generate_audio = lambda scripts: [f"tmp/avpmas_assets/audio_{idx}.mp3" for idx in range(len(scripts))]
        for idx in range(5):
            with open(f"tmp/avpmas_assets/audio_{idx}.mp3", "w") as f: f.write("mock")
            
        # Mock BGM
        with open("tmp/avpmas_assets/mock_bgm.mp3", "w") as f: f.write("mock")
        import src.utils.bgm_fetcher as bf
        original_bgm = bf.fetch_bgm
        bf.fetch_bgm = lambda mood: "tmp/avpmas_assets/mock_bgm.mp3"
        
        # Randomly break pollinations
        import src.utils.image_generator as ig
        original_sd = ig.generate_image_local_sd
        ig.generate_image_local_sd = lambda p, path: False
        
        original_pollinations = ig.generate_image_pollinations
        def fast_mock_pollinations(prompt, path):
            if random.random() < 0.4: return False
            with open(path, "w") as f: f.write("mock")
            return True
        ig.generate_image_pollinations = fast_mock_pollinations
        
        # Run Asset Generator
        state = asset_generator_node(state)
        
        # Restore pollinations and BGM
        ig.generate_image_pollinations = original_pollinations
        ig.generate_image_local_sd = original_sd
        bf.fetch_bgm = original_bgm
        
        # MOCK ASSEMBLY to just apply strict validation logic directly
        from src.utils.image_generator import _create_dummy_image
        for idx, scene in enumerate(state["script_scenes"]):
            img = scene.get("image_file_path")
            if not img or not os.path.exists(img) or os.path.getsize(img) == 0:
                img = f"tmp/avpmas_assets/strict_fallback_{idx}.jpg"
                _create_dummy_image("Fallback", img)
                scene["image_file_path"] = img
                scene["image_source"] = "pil_fallback"
        
        state["final_video_path"] = "tmp/avpmas_output/mock_video.mp4"
        with open(state["final_video_path"], "w") as f: f.write("mock video")
            
        # Run QA 
        from src.judges.qa_judge import qa_judge_node
        state = qa_judge_node(state)
        
        vc_score = state.get("visual_coverage_score", 0)
        fb_score = state.get("fallback_percentage", 0)
        
        total_coverage += vc_score
        total_fallback += fb_score
        
        if state["qa_score"] > best_score:
            best_score = state["qa_score"]
            best_video = f"Video {i+1} ({topic})"
            
        if state["qa_score"] < worst_score:
            worst_score = state["qa_score"]
            worst_video = f"Video {i+1} ({topic})"
            
        scene_count = len(state["script_scenes"])
        image_count = sum(1 for s in state["script_scenes"] if s.get("image_file_path"))
        real_images = sum(1 for s in state["script_scenes"] if s.get("image_source") != "pil_fallback")
        fallback_images = sum(1 for s in state["script_scenes"] if s.get("image_source") == "pil_fallback")
        
        report_lines.append(f"### Video {i+1}: {topic}")
        report_lines.append(f"- Scene Count: {scene_count}")
        report_lines.append(f"- Image Count: {image_count}")
        report_lines.append(f"- Scenes using real images: {real_images}")
        report_lines.append(f"- Scenes using fallback images: {fallback_images}")
        report_lines.append(f"- Visual Coverage: {vc_score:.1f}%")
        report_lines.append(f"- Fallback Usage: {fb_score:.1f}%\n")
        
    avg_coverage = total_coverage / len(TOPICS)
    avg_fallback = total_fallback / len(TOPICS)
    
    report_lines.insert(1, f"**Average Visual Coverage:** {avg_coverage:.1f}%")
    report_lines.insert(2, f"**Average Fallback Usage:** {avg_fallback:.1f}%")
    report_lines.insert(3, f"**Best Video:** {best_video} (QA: {best_score})")
    report_lines.insert(4, f"**Worst Video:** {worst_video} (QA: {worst_score})\n")
    
    with open("visual_coverage_report.md", "w") as f:
        f.write("\n".join(report_lines))
        
    print(f"\n--- TEST COMPLETE ---")
    print(f"Average Visual Coverage: {avg_coverage:.1f}%")
    print(f"Average Fallback Usage: {avg_fallback:.1f}%")

if __name__ == "__main__":
    run_test()
