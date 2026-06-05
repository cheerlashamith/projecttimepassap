import os
import subprocess
from src.utils.bgm_fetcher import fetch_bgm
from src.utils.video_assembler import assemble_video

def main():
    print("Testing BGM Fetcher...")
    bgm_path = fetch_bgm("lofi")
    print(f"BGM Path: {bgm_path}")
    
    # Create dummy image
    img_path = "/tmp/dummy.jpg"
    os.makedirs("/tmp", exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=1080x1920", "-frames:v", "1", img_path], check=True)
    
    # Create dummy audio
    aud_path = "/tmp/dummy.m4a"
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "3", aud_path], check=True)
    
    scenes = [
        {
            "image_path": img_path,
            "audio_path": aud_path,
            "subtitle_text": "This is a test subtitle for the video assembly.",
            "start_time": 0,
            "end_time": 3
        }
    ]
    
    print("Testing Video Assembler...")
    try:
        out = assemble_video(scenes, bgm_path, "test_output.mp4")
        print(f"Successfully assembled video at: {out}")
    except Exception as e:
        print(f"Assembly failed: {e}")

if __name__ == "__main__":
    main()
