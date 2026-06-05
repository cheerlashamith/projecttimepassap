"""
gpu_validation.py
=================
Standalone GPU Validation Script for AVPMAS Image Pipeline.

Verifies:
  1. torch.cuda.is_available()
  2. GPU name
  3. VRAM capacity
  4. VRAM allocation
  5. Diffusers pipeline loading (stabilityai/sd-turbo)
  6. Successful single image generation
  7. Image saved and reported

Usage:
    venv\Scripts\python.exe gpu_validation.py
"""

import os
import time
import traceback

PASSED = []
FAILED = []

def check(label, fn):
    try:
        result = fn()
        PASSED.append(label)
        return result
    except Exception as e:
        FAILED.append((label, traceback.format_exc()))
        print(f"  [FAIL] {label}: {e}")
        return None

def separator(title):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print('='*60)

# ──────────────────────────────────────────────────────────────
# STEP 1: Torch + CUDA
# ──────────────────────────────────────────────────────────────
separator("STEP 1: Torch / CUDA")

import torch

torch_ver = check("Torch import", lambda: torch.__version__)
print(f"  Torch version       : {torch_ver}")

cuda_ok = check("CUDA available", lambda: torch.cuda.is_available() or (_ for _ in ()).throw(RuntimeError("CUDA not available")))
print(f"  CUDA available      : {torch.cuda.is_available()}")
print(f"  CUDA version        : {torch.version.cuda}")

if torch.cuda.is_available():
    gpu_name = check("GPU name", lambda: torch.cuda.get_device_name(0))
    print(f"  GPU name            : {gpu_name}")

    props = torch.cuda.get_device_properties(0)
    total_vram_gb = props.total_memory / 1024**3
    check("VRAM capacity", lambda: total_vram_gb)
    print(f"  Total VRAM          : {total_vram_gb:.2f} GB")

    # ── VRAM allocation test ──────────────────────────────────
    separator("STEP 2: VRAM Allocation Test")

    def alloc_test():
        t = torch.zeros(1024, 1024, device="cuda", dtype=torch.float32)
        alloc = torch.cuda.memory_allocated() / 1024**3
        del t
        torch.cuda.empty_cache()
        return alloc

    alloc_gb = check("VRAM allocation (4 MB tensor)", alloc_test)
    print(f"  Allocated           : {alloc_gb:.4f} GB")
    print(f"  Alloc test          : PASSED")
else:
    print("  [SKIP] VRAM tests skipped — CUDA not available")

# ──────────────────────────────────────────────────────────────
# STEP 3: Diffusers pipeline load
# ──────────────────────────────────────────────────────────────
separator("STEP 3: Diffusers Pipeline Load (sd-turbo)")

pipe = None

def load_pipeline():
    global pipe
    from diffusers import AutoPipelineForText2Image
    t0 = time.time()
    p = AutoPipelineForText2Image.from_pretrained(
        "stabilityai/sd-turbo",
        torch_dtype=torch.float16,
        variant="fp16"
    )
    p.to("cuda")
    elapsed = time.time() - t0
    print(f"  Pipeline load time  : {elapsed:.2f}s")
    vram_after_load = torch.cuda.memory_allocated() / 1024**3
    print(f"  VRAM after load     : {vram_after_load:.2f} GB")
    pipe = p
    return p

check("Diffusers pipeline load", load_pipeline)

# ──────────────────────────────────────────────────────────────
# STEP 4: Single image generation
# ──────────────────────────────────────────────────────────────
separator("STEP 4: Single Image Generation Test")

output_path = "tmp/avpmas_assets/gpu_validation_output.jpg"
os.makedirs("tmp/avpmas_assets", exist_ok=True)

def generate_test_image():
    global pipe
    if pipe is None:
        raise RuntimeError("Pipeline not loaded — cannot generate image")

    torch.cuda.reset_peak_memory_stats()
    prompt = "A cinematic visualization of AI and the future of technology, ultra HD, dramatic lighting"
    t0 = time.time()
    image = pipe(
        prompt=prompt,
        num_inference_steps=2,
        guidance_scale=0.0
    ).images[0]
    latency = time.time() - t0
    image = image.resize((1080, 1920))
    image.save(output_path)

    peak_vram = torch.cuda.max_memory_allocated() / 1024**3
    size_bytes = os.path.getsize(output_path)

    print(f"  Prompt              : {prompt[:60]}...")
    print(f"  Output path         : {output_path}")
    print(f"  File size           : {size_bytes // 1024} KB")
    print(f"  Generation latency  : {latency:.2f}s")
    print(f"  Model               : stabilityai/sd-turbo (fp16)")
    print(f"  Peak VRAM consumed  : {peak_vram:.2f} GB")
    return latency, peak_vram, output_path

gen_result = check("Single image generation", generate_test_image)

# ──────────────────────────────────────────────────────────────
# FINAL REPORT
# ──────────────────────────────────────────────────────────────
separator("VALIDATION SUMMARY")
print(f"  Checks PASSED       : {len(PASSED)}")
print(f"  Checks FAILED       : {len(FAILED)}")
print()

if FAILED:
    print("  FAILED CHECKS:")
    for label, tb in FAILED:
        print(f"\n  [{label}]")
        print("  " + tb.replace("\n", "\n  "))
    print("  STATUS: [FAIL] GPU VALIDATION FAILED")
else:
    print("  STATUS: [PASS] GPU VALIDATION PASSED")
    if gen_result:
        latency, peak_vram, path = gen_result
        print(f"\n  Real Image Details:")
        print(f"    File path         : {path}")
        print(f"    Generation latency: {latency:.2f}s")
        print(f"    Model used        : stabilityai/sd-turbo (fp16, 2 steps)")
        print(f"    GPU memory used   : {peak_vram:.2f} GB")
