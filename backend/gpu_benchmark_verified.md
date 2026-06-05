# gpu_benchmark_verified.md
**Run date:** 2026-06-03 15:41:23  
**Interpreter:** `venv\Scripts\python.exe` (Torch 2.5.1+cu121, CUDA 12.1)  
**GPU:** NVIDIA GeForce RTX 4060 Laptop GPU  
**Total VRAM:** 8.00 GB  

---

## Aggregate Metrics

| Metric | Value |
|--------|-------|
| Total images | 100 |
| Real images | 100 (100.0%) |
| Fallback images | 0 (0.0%) |
| Cold start latency | 19.50s |
| Warm latency average | 0.63s |
| Average latency | 0.82s |
| P50 latency | 0.66s |
| P95 latency | 0.76s |
| Peak VRAM | 3.02 GB |
| Avg VRAM per image | 2.43 GB |
| GPU utilization | 58% |
| First image timestamp | 2026-06-03 15:40:20 |
| Last image timestamp | 2026-06-03 15:41:23 |
| Total elapsed | 82.2s |

---

## Verification Criteria

| Criterion | Required | Actual | Pass? |
|-----------|----------|--------|-------|
| Fallback percentage | <= 5% | 0.0% | YES |
| Real image percentage | >= 95% | 100.0% | YES |

**BENCHMARK VERDICT: [PASSED]**

---

## 10 Random Sample Images

| # | Path | Source | Latency | File Size |
|---|------|--------|---------|-----------|
| 1 | `tmp/avpmas_assets/bench_img_81.jpg` | diffusers | 0.54s | 213.1 KB |
| 2 | `tmp/avpmas_assets/bench_img_14.jpg` | diffusers | 0.76s | 215.7 KB |
| 3 | `tmp/avpmas_assets/bench_img_3.jpg` | diffusers | 0.63s | 204.0 KB |
| 4 | `tmp/avpmas_assets/bench_img_94.jpg` | diffusers | 0.54s | 223.8 KB |
| 5 | `tmp/avpmas_assets/bench_img_35.jpg` | diffusers | 0.66s | 194.5 KB |
| 6 | `tmp/avpmas_assets/bench_img_31.jpg` | diffusers | 0.70s | 209.5 KB |
| 7 | `tmp/avpmas_assets/bench_img_28.jpg` | diffusers | 0.72s | 229.6 KB |
| 8 | `tmp/avpmas_assets/bench_img_17.jpg` | diffusers | 0.67s | 195.6 KB |
| 9 | `tmp/avpmas_assets/bench_img_13.jpg` | diffusers | 0.67s | 213.3 KB |
| 10 | `tmp/avpmas_assets/bench_img_86.jpg` | diffusers | 0.50s | 196.6 KB |

---

## Per-Image Log (first 20 + last 5)

| # | Source | Latency | Success | Fallback | VRAM GB | Timestamp |
|---|--------|---------|---------|----------|---------|-----------|
| 0 | diffusers | 19.50s | True | False | 2.43 | 2026-06-03 15:40:20 |
| 1 | diffusers | 0.69s | True | False | 2.43 | 2026-06-03 15:40:21 |
| 2 | diffusers | 0.65s | True | False | 2.43 | 2026-06-03 15:40:22 |
| 3 | diffusers | 0.63s | True | False | 2.43 | 2026-06-03 15:40:22 |
| 4 | diffusers | 0.63s | True | False | 2.43 | 2026-06-03 15:40:23 |
| 5 | diffusers | 0.66s | True | False | 2.43 | 2026-06-03 15:40:23 |
| 6 | diffusers | 0.66s | True | False | 2.43 | 2026-06-03 15:40:24 |
| 7 | diffusers | 0.68s | True | False | 2.43 | 2026-06-03 15:40:25 |
| 8 | diffusers | 0.63s | True | False | 2.43 | 2026-06-03 15:40:25 |
| 9 | diffusers | 0.65s | True | False | 2.43 | 2026-06-03 15:40:26 |
| 10 | diffusers | 0.68s | True | False | 2.43 | 2026-06-03 15:40:27 |
| 11 | diffusers | 0.63s | True | False | 2.43 | 2026-06-03 15:40:27 |
| 12 | diffusers | 0.66s | True | False | 2.43 | 2026-06-03 15:40:28 |
| 13 | diffusers | 0.67s | True | False | 2.43 | 2026-06-03 15:40:29 |
| 14 | diffusers | 0.76s | True | False | 2.43 | 2026-06-03 15:40:30 |
| 15 | diffusers | 0.75s | True | False | 2.43 | 2026-06-03 15:40:30 |
| 16 | diffusers | 0.76s | True | False | 2.43 | 2026-06-03 15:40:31 |
| 17 | diffusers | 0.67s | True | False | 2.43 | 2026-06-03 15:40:32 |
| 18 | diffusers | 0.68s | True | False | 2.43 | 2026-06-03 15:40:32 |
| 19 | diffusers | 0.70s | True | False | 2.43 | 2026-06-03 15:40:33 |
| 95 | diffusers | 0.51s | True | False | 2.43 | 2026-06-03 15:41:21 |
| 96 | diffusers | 0.58s | True | False | 2.43 | 2026-06-03 15:41:21 |
| 97 | diffusers | 0.54s | True | False | 2.43 | 2026-06-03 15:41:22 |
| 98 | diffusers | 0.54s | True | False | 2.43 | 2026-06-03 15:41:22 |
| 99 | diffusers | 0.52s | True | False | 2.43 | 2026-06-03 15:41:23 |

*Full per-image data available in `gpu_benchmark_per_image.jsonl`*