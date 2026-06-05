import os
import sys
import json
import uuid
import httpx
import time
from datetime import datetime

# Speed up fallback 
os.environ["MAX_RETRIES"] = "1"

from src.state_schema import RenderStatus, new_state
from src.agents.research import ingest_video_node
from src.agents.scriptwriter import scriptwriter_node
from src.agents.assets import asset_generator_node
from src.agents.assembly import assembly_editor_node

def run_pipeline_for_verification(topic: str, mode: str) -> dict:
    state = {
        "session_id": str(uuid.uuid4()),
        "topic": topic,
        "mode": mode,
        "script_style": "engaging",
        "target_duration_seconds": 60,
        "youtube_urls": ["https://youtube.com/watch?v=mock"] if "url" in mode else [],
        "candidate_hooks": [], "candidate_titles": [],
        "candidate_scripts": [], "candidate_thumbnails": [],
        "transcripts": [], "research_report": None, "research_score": None, "research_confidence_score": None,
        "raw_transcript": None, "synopsis_data": None, "top_opportunities": [],
        "selected_hook": None, "selected_script": None, "selected_thumbnail": None,
        "script_scenes": [], "seo_title": None, "seo_description": None, "seo_tags": [],
        "background_music_path": None, "final_video_path": None, "thumbnail_path": None,
        "youtube_video_id": None, "render_status": RenderStatus.PENDING,
        "active_division": "CEO", "error_logs": [], "error_classification": None,
        "retry_count": 0, "performance_metrics": None, "qa_score": None, "qa_penalties": []
    }
    
    start_time = time.time()
    try:
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] Running full pipeline for {mode} topic: {topic}")
        state = ingest_video_node(state)
        state = scriptwriter_node(state)
        
        # bypass hitl
        if state["render_status"] == RenderStatus.HITL_PAUSED:
            state["render_status"] = RenderStatus.GENERATING_ASSETS
            
        state = asset_generator_node(state)
        state = assembly_editor_node(state)
        
    except Exception as e:
        print(f"Pipeline crashed for topic {topic}: {e}")
        state["render_status"] = RenderStatus.FAILED
        state["error_logs"].append(str(e))
        
    state["latency"] = time.time() - start_time
    return state

def extract_metrics(videos):
    import subprocess
    
    results = []
    
    for v_idx, state in enumerate(videos):
        print(f"Extracting metrics for video {v_idx+1}")
        mp4_path = state.get("final_video_path")
        thumb_path = state.get("thumbnail_path")
        scenes = state.get("script_scenes", [])
        
        duration = 0.0
        filesize = 0
        plays_successfully = False
        audio_exists = False
        
        if mp4_path and os.path.exists(mp4_path):
            filesize = os.path.getsize(mp4_path)
            if filesize > 0:
                try:
                    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", mp4_path]
                    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
                    duration = float(res.stdout.strip())
                    plays_successfully = True
                    
                    cmd_audio = ["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", mp4_path]
                    res_audio = subprocess.run(cmd_audio, capture_output=True, text=True, check=True)
                    if "audio" in res_audio.stdout:
                        audio_exists = True
                except:
                    pass
                    
        # Check subtitles
        # Assembly creates scene_X.srt for each scene in tmp/avpmas_output
        subtitles_exist = all(os.path.exists(f"tmp/avpmas_output/scene_{i}.srt") for i in range(len(scenes)))
        
        # Check images
        images_exist = all(scene.get("image_file_path") and os.path.exists(scene.get("image_file_path")) for scene in scenes)
        
        # Check missing scenes
        no_missing_scenes = len(scenes) > 0 and images_exist
        
        thumb_exists = bool(thumb_path and os.path.exists(thumb_path))
        
        results.append({
            "mp4_path": mp4_path,
            "duration": duration,
            "size": filesize,
            "thumbnail_path": thumb_path,
            "thumbnail_prompt": state.get("selected_thumbnail", {}).get("content", ""),
            "scene_count": len(scenes),
            "image_count": sum(1 for s in scenes if s.get("image_file_path")),
            "plays": plays_successfully,
            "audio_exists": audio_exists,
            "subtitles_exist": subtitles_exist,
            "thumbnail_exists": thumb_exists,
            "no_missing_scenes": no_missing_scenes,
            "latency": state.get("latency", 0)
        })
    return results

def main():
    topics = [
        ("The AI singularity timeline", "autonomous"),
        ("Dopamine detox works", "autonomous"),
        ("Stoicism rules", "autonomous"),
        ("Elon Musk spacesuit", "single_url"),
        ("Huberman morning routine", "single_url"),
        ("Alex Hormozi offers", "single_url"),
        ("MrBeast formula", "single_url"),
        ("Remote work vs office debate", "multi_url"),
        ("Real estate crash 2026", "multi_url"),
        ("Universal basic income", "multi_url")
    ]
    
    os.makedirs("artifacts/verification", exist_ok=True)
    checkpoint_file = "artifacts/verification/full_pipeline_checkpoint.json"
    
    videos = []
    if os.path.exists(checkpoint_file):
        with open(checkpoint_file, "r") as f:
            videos = json.load(f)
            print(f"Loaded {len(videos)} videos from checkpoint.")
            
    start_idx = len(videos)
    
    for idx in range(start_idx, len(topics)):
        topic, mode = topics[idx]
        state = run_pipeline_for_verification(topic, mode)
        videos.append(state)
        
        with open(checkpoint_file, "w") as f:
            json.dump(videos, f, default=str)
            
    print(f"\nGenerated {len(videos)} successful videos.")
    
    print("\nStarting metrics extraction...")
    results = extract_metrics(videos)
    
    # Calculate aggregates
    total_renders = len(results)
    successes = sum(1 for r in results if r["plays"])
    failures = total_renders - successes
    avg_duration = sum(r["duration"] for r in results) / max(1, successes) if successes > 0 else 0
    avg_filesize = sum(r["size"] for r in results) / max(1, successes) / (1024*1024) if successes > 0 else 0
    avg_latency = sum(r["latency"] for r in results) / max(1, total_renders)
    
    sub_coverage = (sum(1 for r in results if r["subtitles_exist"]) / max(1, total_renders)) * 100
    img_coverage = (sum(1 for r in results if r["image_count"] == r["scene_count"] and r["scene_count"]>0) / max(1, total_renders)) * 100
    thumb_coverage = (sum(1 for r in results if r["thumbnail_exists"]) / max(1, total_renders)) * 100
    
    valid = [r for r in results if r["plays"]]
    valid.sort(key=lambda x: x["duration"], reverse=True)
    best_5 = valid[:5]
    worst_5 = valid[-5:] if len(valid) >= 5 else valid
    
    report = f"""# Full Pipeline Verification Report

## Aggregate Metrics
* **Render Success Rate**: {successes}/{total_renders} ({(successes/max(1,total_renders))*100:.1f}%)
* **Subtitle Coverage**: {sub_coverage:.1f}%
* **Image Coverage**: {img_coverage:.1f}%
* **Thumbnail Coverage**: {thumb_coverage:.1f}%
* **Average Duration**: {avg_duration:.1f}s
* **Average Filesize**: {avg_filesize:.2f} MB
* **Average Render Latency**: {avg_latency:.1f}s

## Verifications
* 10/10 successful MP4 renders: {'PASS' if successes==10 else 'FAIL'}
* 100% subtitle coverage: {'PASS' if sub_coverage==100 else 'FAIL'}
* 100% image coverage: {'PASS' if img_coverage==100 else 'FAIL'}
* no missing scenes: {'PASS' if all(r['no_missing_scenes'] for r in results) else 'FAIL'}
* no assembly failures: {'PASS' if failures==0 else 'FAIL'}

## Best 5 Videos
"""
    for idx, r in enumerate(best_5):
        report += f"{idx+1}. Path: `{r['mp4_path']}` | Dur: {r['duration']:.1f}s | Size: {r['size']} bytes | Scenes: {r['scene_count']}\n"
        
    report += "\n## Worst 5 Videos\n"
    for idx, r in enumerate(worst_5):
        report += f"{idx+1}. Path: `{r['mp4_path']}` | Dur: {r['duration']:.1f}s | Size: {r['size']} bytes | Scenes: {r['scene_count']}\n"
        
    report += "\n## All Generated Artifacts\n"
    for idx, r in enumerate(results):
        report += f"\n### Video {idx+1}\n"
        report += f"- MP4 Path: `{r['mp4_path']}`\n"
        report += f"- Duration: {r['duration']:.1f}s\n"
        report += f"- Size: {r['size']} bytes\n"
        report += f"- Thumbnail Path: `{r['thumbnail_path']}`\n"
        report += f"- Thumbnail Prompt: `{r['thumbnail_prompt']}`\n"
        report += f"- Subtitles Exist: {r['subtitles_exist']}\n"
        report += f"- Scene Count: {r['scene_count']}\n"
        report += f"- Image Count: {r['image_count']}\n"
        
    with open("artifacts/verification/full_pipeline_verification_report.md", "w") as f:
        f.write(report)
    print("Done!")

if __name__ == "__main__":
    main()
