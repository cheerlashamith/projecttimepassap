"""
video_assembler.py  -- NVENC GPU-accelerated, parallel scene render
"""
import os
import subprocess
import tempfile
import textwrap
import shutil
import time
from concurrent.futures import ThreadPoolExecutor, as_completed


def _has_nvenc() -> bool:
    try:
        r = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"],
                           capture_output=True, text=True, timeout=5)
        return "h264_nvenc" in r.stdout
    except Exception:
        return False


# Detect NVENC once at import time
_USE_NVENC = _has_nvenc()
print(f"[video_assembler] NVENC: {'YES (GPU)' if _USE_NVENC else 'NO (CPU fallback)'}")


def _format_srt_time(seconds: float) -> str:
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _generate_srt(text: str, duration: float, srt_path: str):
    lines = textwrap.wrap(text, width=32)
    os.makedirs(os.path.dirname(srt_path) or ".", exist_ok=True)
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write("1\n")
        f.write(f"{_format_srt_time(0.0)} --> {_format_srt_time(max(duration - 0.1, 0.5))}\n")
        f.write("\n".join(lines))
        f.write("\n\n")


def _render_scene(i: int, scene: dict, use_nvenc: bool) -> str | None:
    """Render a single scene to an mp4. Returns the output path or None."""
    from src.utils.image_generator import _create_dummy_image

    img = scene.get("image_file_path") or scene.get("image_path")
    aud = scene.get("audio_file_path") or scene.get("audio_path")
    txt = scene.get("subtitle_text", scene.get("voiceover_script", ""))
    dur = scene.get("end_time", 0) - scene.get("start_time", 0)
    if dur <= 0:
        dur = 5.0

    # -- Fallback visuals --------------------------------------------------
    if not img or not os.path.exists(img) or os.path.getsize(img) == 0:
        os.makedirs("tmp/avpmas_assets", exist_ok=True)
        img = f"tmp/avpmas_assets/fallback_img_{i}.jpg"
        _create_dummy_image(txt or "Scene", img)

    # -- Fallback audio ----------------------------------------------------
    if not aud or not os.path.exists(aud) or os.path.getsize(aud) == 0:
        os.makedirs("tmp/avpmas_assets", exist_ok=True)
        aud = f"tmp/avpmas_assets/fallback_aud_{i}.mp3"
        try:
            from pydub import AudioSegment
            AudioSegment.silent(duration=int(dur * 1000)).export(aud, format="mp3")
        except Exception:
            pass

    # -- SRT subtitle ------------------------------------------------------
    txt_safe = (txt.replace("'", "").replace(":", "")
                   .replace('"', "").replace("\\", ""))
    os.makedirs("tmp/avpmas_output", exist_ok=True)
    srt_path = f"tmp/avpmas_output/scene_{i}.srt"
    _generate_srt(txt_safe, dur, srt_path)

    # Subtitles filter requires escaping colons and backslashes
    # We will use relative path and escape any potential bad characters
    srt_rel = srt_path.replace("\\", "/")
    # Escape colon if it exists (e.g. C:/ -> C\:/)
    srt_escaped = srt_rel.replace(":", "\\:")
    scene_out = f"tmp/avpmas_output/scene_{i}.mp4"
    style = (
        "FontSize=22,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,BorderStyle=1,"
        "Outline=2,Shadow=1,MarginV=50,Alignment=2"
    )

    def _build_cmd(with_subs: bool) -> list:
        vf = (
            f"scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920"
            + (f",subtitles='{srt_escaped}':force_style='{style}'" if with_subs else "")
        )
        if use_nvenc:
            return [
                "ffmpeg", "-y",
                "-loop", "1", "-i", img,
                "-i", aud,
                "-vf", vf,
                "-c:v", "h264_nvenc", "-preset", "p1", "-cq", "28",
                "-profile:v", "main", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "96k",
                "-shortest", "-t", str(dur),
                "-movflags", "+faststart",
                scene_out
            ]
        else:
            return [
                "ffmpeg", "-y",
                "-loop", "1", "-i", img,
                "-i", aud,
                "-vf", vf,
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
                "-tune", "stillimage", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "96k",
                "-shortest", "-t", str(dur),
                "-movflags", "+faststart",
                scene_out
            ]

    for with_subs in (True, False):
        try:
            cmd = _build_cmd(with_subs)
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if r.returncode == 0 and os.path.exists(scene_out):
                return scene_out
            if with_subs:
                print(f"[video_assembler] Scene {i}: subtitles failed, retrying without...")
            else:
                print(f"[video_assembler] Scene {i} failed: {r.stderr[-200:]}")
        except subprocess.TimeoutExpired:
            print(f"[video_assembler] Scene {i} timed out")
        except Exception as exc:
            print(f"[video_assembler] Scene {i} exception: {exc}")
    return None


def assemble_video(scenes: list, background_music_path: str, output_filename: str) -> str:
    os.makedirs("tmp/avpmas_assets", exist_ok=True)
    os.makedirs("tmp/avpmas_output", exist_ok=True)
    output_path = f"tmp/avpmas_output/{output_filename}"

    t_start = time.time()
    print(f"[video_assembler] Rendering {len(scenes)} scenes "
          f"({'NVENC GPU' if _USE_NVENC else 'CPU'})...")

    # -- Parallel scene render ---------------------------------------------
    # NVENC: up to 3 parallel (GPU can handle it for image->video)
    # CPU:   2 parallel (modern CPUs can handle 2)
    workers = 3 if _USE_NVENC else 2
    scene_results = [None] * len(scenes)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_map = {
            pool.submit(_render_scene, i, scene, _USE_NVENC): i
            for i, scene in enumerate(scenes)
        }
        for future in as_completed(future_map):
            i = future_map[future]
            try:
                scene_results[i] = future.result()
            except Exception as exc:
                print(f"[video_assembler] Scene {i} render exception: {exc}")

    scene_files = [p for p in scene_results if p]
    if not scene_files:
        raise RuntimeError("No scenes rendered successfully")

    render_time = time.time() - t_start
    print(f"[video_assembler] {len(scene_files)}/{len(scenes)} scenes rendered in {render_time:.1f}s, concatenating...")

    # -- Concatenate -------------------------------------------------------
    list_file = "tmp/avpmas_output/scenes_list.txt"
    with open(list_file, "w") as f:
        for sf in scene_files:
            abs_path = os.path.abspath(sf).replace("\\", "/")
            f.write(f"file '{abs_path}'\n")

    combined = "tmp/avpmas_output/combined.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", list_file, "-c", "copy", combined],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )

    # -- Mix BGM -----------------------------------------------------------
    if background_music_path and os.path.exists(background_music_path):
        bgm_cmd = [
            "ffmpeg", "-y",
            "-i", combined,
            "-i", background_music_path,
            "-filter_complex",
            "[1:a]volume=0.08,apad[bgm];[0:a][bgm]amix=inputs=2:duration=first[aout]",
            "-map", "0:v", "-map", "[aout]",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart",
            output_path
        ]
        r = subprocess.run(bgm_cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"[video_assembler] BGM mix failed - copying without BGM")
            shutil.copy2(combined, output_path)
    else:
        shutil.copy2(combined, output_path)

    total_time = time.time() - t_start
    size_mb = os.path.getsize(output_path) / 1024 / 1024
    print(f"[video_assembler] Output: {output_path} ({size_mb:.1f} MB) in {total_time:.1f}s total")
    return output_path
