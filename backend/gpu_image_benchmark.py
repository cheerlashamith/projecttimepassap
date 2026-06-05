"""
gpu_image_benchmark.py  (verified run — venv\Scripts\python.exe)
================================================================
Generates 100 benchmark images sequentially via the corrected interpreter.
Logs per-image: source, latency, success/failure, fallback.
Writes gpu_benchmark_verified.md on completion.
"""

import os
import time
import json
import random
import statistics
import subprocess
from datetime import datetime
from src.utils.image_generator import generate_image

OUTPUT_DIR   = "tmp/avpmas_assets"
REPORT_PATH  = "gpu_benchmark_verified.md"
PER_IMG_LOG  = "gpu_benchmark_per_image.jsonl"
TOTAL_IMAGES = 100

def get_vram_allocated_gb():
    try:
        import torch
        return round(torch.cuda.memory_allocated() / 1024**3, 4)
    except Exception:
        return 0.0

def get_peak_vram_gb():
    try:
        import torch
        return round(torch.cuda.max_memory_allocated() / 1024**3, 4)
    except Exception:
        return 0.0

def reset_peak_vram():
    try:
        import torch
        torch.cuda.reset_peak_memory_stats()
    except Exception:
        pass

def get_gpu_util():
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=utilization.gpu",
             "--format=csv,noheader,nounits"],
            stderr=subprocess.DEVNULL
        ).decode().strip()
        return out
    except Exception:
        return "N/A"

def run_benchmark():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    try:
        import torch
        print(f"Torch         : {torch.__version__}")
        print(f"CUDA available: {torch.cuda.is_available()}")
        print(f"CUDA version  : {torch.version.cuda}")
        if torch.cuda.is_available():
            print(f"GPU           : {torch.cuda.get_device_name(0)}")
            total_vram = torch.cuda.get_device_properties(0).total_memory / 1024**3
            print(f"Total VRAM    : {total_vram:.2f} GB")
    except ImportError:
        print("FATAL: torch not installed in this interpreter!")
        return

    print(f"\nStarting 100-image GPU benchmark...")
    print("=" * 64)

    per_image_records = []
    vram_samples      = []
    bench_start       = time.time()
    first_ts          = None
    last_ts           = None

    reset_peak_vram()

    if os.path.exists(PER_IMG_LOG):
        os.remove(PER_IMG_LOG)

    for i in range(TOTAL_IMAGES):
        prompt = (
            f"A cinematic visualization of the future of AI and technology, "
            f"dramatic lighting, ultra HD, scene {i}"
        )
        path = f"{OUTPUT_DIR}/bench_img_{i}.jpg"

        source, latency = generate_image(prompt, path)
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if first_ts is None:
            first_ts = ts
        last_ts = ts

        success  = os.path.exists(path) and os.path.getsize(path) > 1024
        fallback = source == "pil_fallback"
        vram_now = get_vram_allocated_gb()
        vram_samples.append(vram_now)

        record = {
            "index":       i,
            "path":        path,
            "source":      source,
            "latency_s":   round(latency, 4),
            "success":     success,
            "fallback":    fallback,
            "vram_gb":     vram_now,
            "timestamp":   ts,
            "file_size_kb": round(os.path.getsize(path) / 1024, 1) if success else 0,
        }
        per_image_records.append(record)

        with open(PER_IMG_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")

        status_str = "REAL    " if not fallback else "FALLBACK"
        print(f"  [{i+1:03d}/100] {status_str} | {source:<20} | {latency:.2f}s | VRAM:{vram_now:.2f}GB | {ts}")

        if (i + 1) % 10 == 0:
            print(f"  {'-'*60}")
            print(f"  Checkpoint {i+1}/100 | Peak VRAM: {get_peak_vram_gb():.2f} GB")
            print(f"  {'-'*60}")

    bench_end  = time.time()
    total_time = bench_end - bench_start

    latencies      = [r["latency_s"] for r in per_image_records]
    real_records   = [r for r in per_image_records if not r["fallback"]]
    fall_records   = [r for r in per_image_records if r["fallback"]]
    real_count     = len(real_records)
    fallback_count = len(fall_records)
    real_pct       = real_count / TOTAL_IMAGES * 100
    fallback_pct   = fallback_count / TOTAL_IMAGES * 100

    cold_start = latencies[0]
    warm_lats  = latencies[1:]
    warm_avg   = statistics.mean(warm_lats) if warm_lats else 0.0
    avg_lat    = statistics.mean(latencies)
    sorted_lats= sorted(latencies)
    p50        = sorted_lats[int(len(sorted_lats) * 0.50)]
    p95        = sorted_lats[int(len(sorted_lats) * 0.95)]
    peak_vram  = get_peak_vram_gb()
    avg_vram   = round(statistics.mean(vram_samples), 4) if vram_samples else 0.0
    gpu_util   = get_gpu_util()

    random.seed(42)
    sample_pool = real_records if real_records else per_image_records
    sample_imgs = random.sample(sample_pool, min(10, len(sample_pool)))

    passed = fallback_pct <= 5.0 and real_pct >= 95.0
    verdict = "[PASSED]" if passed else "[FAILED]"

    print("\n" + "=" * 64)
    print("  BENCHMARK COMPLETE")
    print("=" * 64)
    print(f"  Total images          : {TOTAL_IMAGES}")
    print(f"  Real images           : {real_count} ({real_pct:.1f}%)")
    print(f"  Fallback images       : {fallback_count} ({fallback_pct:.1f}%)")
    print(f"  Cold start latency    : {cold_start:.2f}s")
    print(f"  Warm latency avg      : {warm_avg:.2f}s")
    print(f"  Average latency       : {avg_lat:.2f}s")
    print(f"  P50 latency           : {p50:.2f}s")
    print(f"  P95 latency           : {p95:.2f}s")
    print(f"  Peak VRAM             : {peak_vram:.2f} GB")
    print(f"  Avg VRAM per image    : {avg_vram:.2f} GB")
    print(f"  GPU utilization       : {gpu_util}%")
    print(f"  First image timestamp : {first_ts}")
    print(f"  Last image timestamp  : {last_ts}")
    print(f"  Total elapsed         : {total_time:.1f}s")
    print(f"  Fallback <= 5%        : {'YES' if fallback_pct <= 5 else 'NO'} ({fallback_pct:.1f}%)")
    print(f"  Real >= 95%           : {'YES' if real_pct >= 95 else 'NO'} ({real_pct:.1f}%)")
    print(f"  BENCHMARK VERDICT     : {verdict}")

    try:
        torch_ver = torch.__version__
        cuda_ver  = torch.version.cuda
        gpu_name  = torch.cuda.get_device_name(0)
        vram_cap  = torch.cuda.get_device_properties(0).total_memory / 1024**3
    except Exception:
        torch_ver = cuda_ver = gpu_name = "unknown"
        vram_cap  = 0.0

    lines = []
    lines.append("# gpu_benchmark_verified.md")
    lines.append(f"**Run date:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  ")
    lines.append(f"**Interpreter:** `venv\\Scripts\\python.exe` (Torch {torch_ver}, CUDA {cuda_ver})  ")
    lines.append(f"**GPU:** {gpu_name}  ")
    lines.append(f"**Total VRAM:** {vram_cap:.2f} GB  ")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Aggregate Metrics")
    lines.append("")
    lines.append("| Metric | Value |")
    lines.append("|--------|-------|")
    lines.append(f"| Total images | {TOTAL_IMAGES} |")
    lines.append(f"| Real images | {real_count} ({real_pct:.1f}%) |")
    lines.append(f"| Fallback images | {fallback_count} ({fallback_pct:.1f}%) |")
    lines.append(f"| Cold start latency | {cold_start:.2f}s |")
    lines.append(f"| Warm latency average | {warm_avg:.2f}s |")
    lines.append(f"| Average latency | {avg_lat:.2f}s |")
    lines.append(f"| P50 latency | {p50:.2f}s |")
    lines.append(f"| P95 latency | {p95:.2f}s |")
    lines.append(f"| Peak VRAM | {peak_vram:.2f} GB |")
    lines.append(f"| Avg VRAM per image | {avg_vram:.2f} GB |")
    lines.append(f"| GPU utilization | {gpu_util}% |")
    lines.append(f"| First image timestamp | {first_ts} |")
    lines.append(f"| Last image timestamp | {last_ts} |")
    lines.append(f"| Total elapsed | {total_time:.1f}s |")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Verification Criteria")
    lines.append("")
    lines.append("| Criterion | Required | Actual | Pass? |")
    lines.append("|-----------|----------|--------|-------|")
    lines.append(f"| Fallback percentage | <= 5% | {fallback_pct:.1f}% | {'YES' if fallback_pct <= 5 else 'NO'} |")
    lines.append(f"| Real image percentage | >= 95% | {real_pct:.1f}% | {'YES' if real_pct >= 95 else 'NO'} |")
    lines.append("")
    lines.append(f"**BENCHMARK VERDICT: {verdict}**")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## 10 Random Sample Images")
    lines.append("")
    lines.append("| # | Path | Source | Latency | File Size |")
    lines.append("|---|------|--------|---------|-----------|")
    for idx, s in enumerate(sample_imgs):
        lines.append(f"| {idx+1} | `{s['path']}` | {s['source']} | {s['latency_s']:.2f}s | {s['file_size_kb']} KB |")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## Per-Image Log (first 20 + last 5)")
    lines.append("")
    lines.append("| # | Source | Latency | Success | Fallback | VRAM GB | Timestamp |")
    lines.append("|---|--------|---------|---------|----------|---------|-----------|")
    show = per_image_records[:20] + per_image_records[-5:]
    for r in show:
        lines.append(
            f"| {r['index']} | {r['source']} | {r['latency_s']:.2f}s "
            f"| {r['success']} | {r['fallback']} | {r['vram_gb']:.2f} | {r['timestamp']} |"
        )
    lines.append("")
    lines.append(f"*Full per-image data available in `{PER_IMG_LOG}`*")

    with open(REPORT_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"\n  Report  : {REPORT_PATH}")
    print(f"  Log     : {PER_IMG_LOG}")


if __name__ == "__main__":
    run_benchmark()

