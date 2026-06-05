"""
image_generator.py
------------------
Priority cascade:
  1. Local SD Turbo on RTX 4060        (2-4s each, best quality)
  2. Gemini Imagen via API             (5-10s, good quality)
  3. HuggingFace Inference API         (20-40s each, good quality)
  4. Pollinations.ai                   (if no paywall)
  5. PIL gradient fallback             (instant, decent-looking)

The SD pipe is loaded once (lazy, guarded by a lock).
"""

import os
import gc
import io
import time
import base64
import socket
import random
import math
import textwrap
import requests
import urllib.parse
import traceback
from threading import Lock
from concurrent.futures import ThreadPoolExecutor, as_completed

from dotenv import load_dotenv
load_dotenv()

# --- SD Pipe singleton -------------------------------------------------------
_SD_PIPE = None
_SD_LOCK = Lock()
_SD_LOADED = False   # True once we've tried loading (avoids repeated attempts)


def _get_sd_pipe():
    global _SD_PIPE, _SD_LOADED
    if _SD_LOADED:
        return _SD_PIPE
    with _SD_LOCK:
        if _SD_LOADED:
            return _SD_PIPE
        try:
            import torch
            if not torch.cuda.is_available():
                print("[image_generator] CUDA not available - skipping local SD")
                return None

            vram_gb = torch.cuda.get_device_properties(0).total_memory / 1024 ** 3
            print(f"[image_generator] RTX detected - {vram_gb:.1f} GB VRAM. Loading SD Turbo...")

            # SD-Turbo MUST use AutoPipelineForText2Image (not StableDiffusionPipeline)
            from diffusers import AutoPipelineForText2Image
            t0 = time.time()
            pipe = AutoPipelineForText2Image.from_pretrained(
                "stabilityai/sd-turbo",
                torch_dtype=torch.float16,
                variant="fp16",
            )
            pipe.to("cuda")
            pipe.set_progress_bar_config(disable=True)

            # warm-up pass (avoids first-call JIT stall)
            try:
                _ = pipe(
                    "warm up test image",
                    num_inference_steps=1,
                    guidance_scale=0.0,
                    width=512, height=512,
                ).images[0]
            except Exception as w_exc:
                print(f"[image_generator] Warmup warning (non-fatal): {w_exc}")
            torch.cuda.empty_cache()
            used = torch.cuda.max_memory_allocated() / 1024 ** 3
            print(f"[image_generator] SD Turbo ready ({time.time()-t0:.1f}s, {used:.1f} GB VRAM used)")
            _SD_PIPE = pipe
            _SD_LOADED = True
            return pipe
        except Exception as exc:
            print(f"[image_generator] SD Turbo load failed: {exc}")
            traceback.print_exc()
            try:
                import torch
                torch.cuda.empty_cache()
            except Exception:
                pass
            _SD_LOADED = True  # don't try again
            return None


def _generate_local_sd(prompt: str, output_path: str) -> bool:
    """Generate image via local SD Turbo on GPU."""
    pipe = _get_sd_pipe()
    if pipe is None:
        return False
    try:
        import torch
        from PIL import Image as PILImage
        enhanced = (
            f"cinematic vertical video scene, {prompt[:200]}, "
            f"high quality, vivid colors, professional lighting, 4k, detailed"
        )
        with torch.no_grad():
            result = pipe(
                prompt=enhanced,
                num_inference_steps=4,
                guidance_scale=0.0,
                width=512,
                height=896,
            )
        image = result.images[0]
        image = image.resize((1080, 1920), PILImage.LANCZOS)
        image.save(output_path, quality=90)
        torch.cuda.empty_cache()
        return True
    except Exception as exc:
        print(f"[image_generator] SD inference failed: {exc}")
        traceback.print_exc()
        try:
            import torch
            torch.cuda.empty_cache()
        except Exception:
            pass
        return False


# --- Gemini Imagen API -------------------------------------------------------
def _generate_gemini_imagen(prompt: str, output_path: str) -> bool:
    """Generate image using Gemini's image generation capability."""
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        return False
    try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp:generateContent?key={api_key}"
        payload = {
            "contents": [{
                "parts": [{
                    "text": f"Generate a cinematic 9:16 vertical image for a video scene: {prompt[:300]}. Make it visually stunning, high quality, vivid colors."
                }]
            }],
            "generationConfig": {
                "responseModalities": ["IMAGE", "TEXT"],
                "temperature": 0.9,
            }
        }
        import httpx
        timeout = httpx.Timeout(connect=10.0, read=30.0, write=15.0, pool=5.0)
        with httpx.Client(timeout=timeout) as client:
            response = client.post(url, json=payload)
            if response.status_code != 200:
                print(f"[image_generator] Gemini Imagen HTTP {response.status_code}")
                return False
            data = response.json()
            # Extract inline image data from response
            candidates = data.get("candidates", [])
            for candidate in candidates:
                parts = candidate.get("content", {}).get("parts", [])
                for part in parts:
                    if "inlineData" in part:
                        mime = part["inlineData"].get("mimeType", "")
                        b64_data = part["inlineData"].get("data", "")
                        if b64_data and "image" in mime:
                            img_bytes = base64.b64decode(b64_data)
                            from PIL import Image as PILImage
                            img = PILImage.open(io.BytesIO(img_bytes))
                            img = img.resize((1080, 1920), PILImage.LANCZOS)
                            img.save(output_path, quality=90)
                            print("[image_generator] Gemini Imagen: SUCCESS")
                            return True
        return False
    except Exception as exc:
        print(f"[image_generator] Gemini Imagen error: {exc}")
        return False


# --- HuggingFace Inference API -----------------------------------------------
def _generate_hf_api(prompt: str, output_path: str) -> bool:
    api_key = os.environ.get("HUGGINGFACE_TOKEN", "")
    if not api_key:
        return False
    models = [
        "black-forest-labs/FLUX.1-schnell",
        "stabilityai/stable-diffusion-xl-base-1.0",
    ]
    headers = {"Authorization": f"Bearer {api_key}"}
    for model in models:
        try:
            url = f"https://api-inference.huggingface.co/models/{model}"
            payload = {
                "inputs": f"cinematic vertical scene, {prompt[:300]}, vivid colors, 4k",
                "parameters": {
                    "width": 576,
                    "height": 1024,
                    "negative_prompt": "blurry, low quality, distorted, text, watermark",
                    "num_inference_steps": 20,
                }
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=60)
            if resp.status_code == 200 and len(resp.content) > 2048:
                ct = resp.headers.get("content-type", "")
                if "image" in ct or resp.content[:4] in [b'\xff\xd8\xff\xe0', b'\x89PNG']:
                    from PIL import Image as PILImage
                    img = PILImage.open(io.BytesIO(resp.content))
                    img = img.resize((1080, 1920), PILImage.LANCZOS)
                    img.save(output_path, quality=90)
                    print(f"[image_generator] HF API ({model}): SUCCESS")
                    return True
            elif resp.status_code == 503:
                print(f"[image_generator] HF API {model}: loading, skipping")
            else:
                print(f"[image_generator] HF API {model}: HTTP {resp.status_code}")
        except Exception as exc:
            print(f"[image_generator] HF API {model} error: {exc}")
    return False


# --- Pollinations -------------------------------------------------------------
def _generate_pollinations(prompt: str, output_path: str) -> bool:
    try:
        encoded = urllib.parse.quote(prompt[:500])
        url = f"https://image.pollinations.ai/prompt/{encoded}?width=1080&height=1920&nologo=true"
        resp = requests.get(url, timeout=25)
        if resp.status_code == 402:
            return False
        if resp.status_code == 200 and len(resp.content) > 2048:
            with open(output_path, "wb") as f:
                f.write(resp.content)
            return True
    except Exception as exc:
        print(f"[image_generator] Pollinations error: {exc}")
    return False


# --- PIL fallback -------------------------------------------------------------
def _create_dummy_image(prompt: str, output_path: str):
    """Improved PIL fallback - cinematic gradient + shapes + text."""
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    width, height = 1080, 1920
    palettes = [
        [(10, 5, 30), (50, 15, 100), (120, 40, 200)],     # Purple
        [(5, 15, 40), (15, 50, 110), (30, 100, 220)],      # Deep blue
        [(35, 8, 8), (80, 20, 30), (170, 50, 60)],         # Crimson
        [(5, 30, 15), (20, 70, 35), (50, 140, 70)],        # Forest green
        [(25, 12, 5), (80, 40, 15), (160, 90, 35)],        # Amber
        [(10, 25, 40), (30, 80, 100), (60, 150, 180)],     # Teal
        [(20, 5, 25), (60, 10, 80), (140, 30, 170)],       # Magenta
        [(5, 10, 20), (20, 30, 60), (50, 80, 140)],        # Navy
    ]
    pal = random.choice(palettes)
    img = Image.new("RGB", (width, height))
    draw = ImageDraw.Draw(img)

    # Diagonal gradient with noise
    for y in range(height):
        t = y / height
        for x in range(0, width, 4):  # Step by 4 for speed
            tx = x / width
            blend = (t * 0.7 + tx * 0.3)
            noise = random.randint(-8, 8)
            r = int(pal[0][0] + (pal[2][0] - pal[0][0]) * blend) + noise
            g = int(pal[0][1] + (pal[2][1] - pal[0][1]) * blend) + noise
            b = int(pal[0][2] + (pal[2][2] - pal[0][2]) * blend) + noise
            r, g, b = max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))
            draw.rectangle([x, y, x+3, y], fill=(r, g, b))

    # Glowing circles with blur effect
    for _ in range(random.randint(5, 10)):
        cx = random.randint(-100, width + 100)
        cy = random.randint(-100, height + 100)
        r = random.randint(80, 400)
        cc = tuple(min(255, x + random.randint(30, 100)) for x in pal[1])
        alpha_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        alpha_draw = ImageDraw.Draw(alpha_img)
        alpha_draw.ellipse([cx - r, cy - r, cx + r, cy + r],
                           fill=cc + (random.randint(30, 70),))
        img = img.convert("RGBA")
        img = Image.alpha_composite(img, alpha_img)
        img = img.convert("RGB")
        draw = ImageDraw.Draw(img)

    # Subtle film grain overlay
    grain = Image.new("L", (width // 4, height // 4))
    grain_draw = ImageDraw.Draw(grain)
    for gy in range(0, height // 4, 2):
        for gx in range(0, width // 4, 2):
            v = random.randint(0, 40)
            grain_draw.point((gx, gy), fill=v)
    grain = grain.resize((width, height), Image.BILINEAR)
    img_arr = img.convert("RGB")
    # Blend grain: just darken slightly
    from PIL import ImageChops
    grain_rgb = Image.merge("RGB", [grain, grain, grain])
    img = ImageChops.add(img_arr, grain_rgb, scale=4)
    draw = ImageDraw.Draw(img)

    # Light streaks
    for _ in range(random.randint(2, 4)):
        y_streak = random.randint(int(height * 0.15), int(height * 0.85))
        streak_col = tuple(min(255, x + 50) for x in pal[1])
        draw.line([(0, y_streak), (width, y_streak)], fill=streak_col, width=random.randint(1, 2))

    # Vignette effect (darken edges)
    vignette = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    vig_draw = ImageDraw.Draw(vignette)
    for i in range(0, 200, 2):
        opacity = int(180 * (1 - i / 200))
        vig_draw.rectangle([0, 0, width, i], fill=(0, 0, 0, opacity))
        vig_draw.rectangle([0, height - i, width, height], fill=(0, 0, 0, opacity))
        vig_draw.rectangle([0, 0, i, height], fill=(0, 0, 0, opacity // 2))
        vig_draw.rectangle([width - i, 0, width, height], fill=(0, 0, 0, opacity // 2))
    img = img.convert("RGBA")
    img = Image.alpha_composite(img, vignette)
    img = img.convert("RGB")
    draw = ImageDraw.Draw(img)

    # Text block
    try:
        font_large = ImageFont.truetype("arial.ttf", 48)
        font_small = ImageFont.truetype("arial.ttf", 36)
    except IOError:
        font_large = ImageFont.load_default()
        font_small = font_large

    lines = textwrap.wrap(prompt, width=28)[:6]
    font = font_large if len(lines) <= 3 else font_small
    line_h = 58 if len(lines) <= 3 else 46
    block_h = len(lines) * line_h
    y_start = (height - block_h) // 2

    # Semi-transparent overlay behind text
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ov_draw = ImageDraw.Draw(overlay)
    padding = 40
    ov_draw.rounded_rectangle(
        [padding, y_start - padding, width - padding, y_start + block_h + padding],
        radius=24, fill=(0, 0, 0, 150)
    )
    img = img.convert("RGBA")
    img = Image.alpha_composite(img, overlay)
    img = img.convert("RGB")
    draw = ImageDraw.Draw(img)

    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        tw = bbox[2] - bbox[0]
        tx = (width - tw) // 2
        # Shadow
        draw.text((tx + 2, y_start + 2), line, fill=(0, 0, 0), font=font)
        draw.text((tx + 1, y_start + 1), line, fill=(30, 30, 30), font=font)
        # White text
        draw.text((tx, y_start), line, fill=(255, 255, 255), font=font)
        y_start += line_h

    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    img.save(output_path, quality=88)


# --- Public interface --------------------------------------------------------
def generate_image(prompt: str, output_path: str) -> tuple:
    """Return (source_name, latency_seconds)."""
    t0 = time.time()

    if _generate_local_sd(prompt, output_path):
        lat = time.time() - t0
        print(f"[image_generator] local_sd OK ({lat:.1f}s)")
        return "local_sd", lat

    if _generate_gemini_imagen(prompt, output_path):
        lat = time.time() - t0
        print(f"[image_generator] gemini_imagen OK ({lat:.1f}s)")
        return "gemini_imagen", lat

    if _generate_hf_api(prompt, output_path):
        lat = time.time() - t0
        print(f"[image_generator] hf_api OK ({lat:.1f}s)")
        return "hf_api", lat

    if _generate_pollinations(prompt, output_path):
        lat = time.time() - t0
        print(f"[image_generator] pollinations OK ({lat:.1f}s)")
        return "pollinations", lat

    print("[image_generator] All APIs failed - PIL fallback")
    _create_dummy_image(prompt, output_path)
    return "pil_fallback", time.time() - t0


def batch_generate_images(prompts: list) -> list:
    """Generate images, sequential if GPU available (avoids VRAM OOM), parallel otherwise."""
    os.makedirs("tmp/avpmas_assets", exist_ok=True)
    if not prompts:
        return []

    # If local SD is available, sequential (GPU can't parallelize safely)
    # Otherwise parallel threads for API calls
    use_gpu = _get_sd_pipe() is not None
    paths = [f"tmp/avpmas_assets/image_{i}.jpg" for i in range(len(prompts))]

    print(f"[image_generator] Generating {len(prompts)} images ({'GPU sequential' if use_gpu else 'parallel API'})...")
    t_start = time.time()
    results = [None] * len(prompts)

    if use_gpu:
        for i, prompt in enumerate(prompts):
            source, latency = generate_image(prompt, paths[i])
            results[i] = {"path": paths[i], "source": source, "latency": latency, "index": i}
            print(f"[image_generator] {i+1}/{len(prompts)} done ({source}, {latency:.1f}s)")
    else:
        workers = min(len(prompts), 4)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            future_map = {
                pool.submit(generate_image, prompt, paths[i]): i
                for i, prompt in enumerate(prompts)
            }
            for future in as_completed(future_map):
                i = future_map[future]
                try:
                    source, latency = future.result()
                    results[i] = {"path": paths[i], "source": source, "latency": latency, "index": i}
                    print(f"[image_generator] {i+1}/{len(prompts)} done ({source}, {latency:.1f}s)")
                except Exception as exc:
                    print(f"[image_generator] Image {i} exception: {exc}")
                    _create_dummy_image(prompts[i], paths[i])
                    results[i] = {"path": paths[i], "source": "pil_fallback", "latency": 0, "index": i}

    elapsed = time.time() - t_start
    print(f"[image_generator] All {len(prompts)} images in {elapsed:.1f}s")
    return results


def generate_thumbnail(prompt: str, session_id: str) -> dict:
    os.makedirs("tmp/avpmas_assets/thumbnails", exist_ok=True)
    path = f"tmp/avpmas_assets/thumbnails/thumbnail_{session_id}.jpg"
    source, latency = generate_image(prompt, path)
    print(f"[image_generator] Thumbnail done | source={source}")
    return {"path": path, "source": source, "latency": latency}


# Pre-warm the SD pipe in a background thread when this module is imported
def _prewarm():
    import threading
    t = threading.Thread(target=_get_sd_pipe, daemon=True)
    t.name = "sd-prewarm"
    t.start()

_prewarm()
