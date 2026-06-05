import os
import time
from src.utils.image_generator import generate_image

def run_benchmark():
    os.makedirs("tmp/avpmas_assets", exist_ok=True)
    total_images = 100 # 20 videos * 5 scenes
    
    print(f"Starting GPU Image Reliability Benchmark ({total_images} images)...")
    
    try:
        # pyrefly: ignore [missing-import]
        import torch
        print(f"CUDA Available: {torch.cuda.is_available()}")
        if torch.cuda.is_available():
            print(f"Device: {torch.cuda.get_device_name(0)}")
    except ImportError:
        print("Torch not installed!")
        
    results = []
    
    start_bench = time.time()
    
    # We must run diffusers sequentially because it fully utilizes VRAM
    for i in range(total_images):
        prompt = f"A cinematic visualization of the future of AI and technology, highly detailed, scene {i}"
        path = f"tmp/avpmas_assets/bench_img_{i}.jpg"
        
        source, latency = generate_image(prompt, path)
        results.append({"source": source, "latency": latency})
        
        if (i+1) % 10 == 0:
            print(f"Progress: {i+1}/{total_images} images generated.")
                
    total_time = time.time() - start_bench
    
    real_count = sum(1 for s in results if s["source"] != "pil_fallback")
    fallback_count = sum(1 for s in results if s["source"] == "pil_fallback")
    
    avg_latency = total_time / total_images if total_images else 0
    latencies = [r["latency"] for r in results]
    cold_start_latency = latencies[0] if latencies else 0
    warm_latencies = latencies[1:] if len(latencies) > 1 else latencies
    warm_latency_avg = sum(warm_latencies) / len(warm_latencies) if warm_latencies else 0
    
    latencies_sorted = sorted(latencies)
    p50_latency = latencies_sorted[int(len(latencies_sorted) * 0.5)] if latencies_sorted else 0
    p95_latency = latencies_sorted[int(len(latencies_sorted) * 0.95)] if latencies_sorted else 0
    
    real_pct = (real_count / total_images) * 100
    fallback_pct = (fallback_count / total_images) * 100
    
    vram_usage = 0
    try:
        # pyrefly: ignore [missing-import]
        import torch
        if torch.cuda.is_available():
            vram_usage = torch.cuda.max_memory_allocated() / (1024**3) # Convert to GB
    except:
        pass
    
    import subprocess
    from datetime import datetime
    
    try:
        gpu_util = subprocess.check_output(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"]).decode().strip()
    except:
        gpu_util = "N/A"
        
    first_time = datetime.fromtimestamp(start_bench).strftime('%Y-%m-%d %H:%M:%S')
    last_time = datetime.fromtimestamp(time.time()).strftime('%Y-%m-%d %H:%M:%S')

    print("\n--- BENCHMARK COMPLETE ---")
    print(f"Total Scenes: {total_images}")
    print(f"Real Images Generated: {real_count}")
    print(f"Fallback Images Generated: {fallback_count}")
    print(f"Cold Start Latency: {cold_start_latency:.2f}s")
    print(f"Warm Average Latency: {warm_latency_avg:.2f}s")
    print(f"Average Generation Latency: {avg_latency:.2f}s")
    print(f"P50 Latency: {p50_latency:.2f}s")
    print(f"P95 Latency: {p95_latency:.2f}s")
    print(f"Real Image Success Rate: {real_pct:.1f}%")
    print(f"Fallback Percentage: {fallback_pct:.1f}%")
    if vram_usage > 0:
        print(f"Peak VRAM Usage: {vram_usage:.2f} GB")
    print(f"GPU Utilization: {gpu_util}%")
    print(f"First Image Generation Time: {first_time}")
    print(f"Last Image Generation Time: {last_time}")
    
    if fallback_pct > 5:
        print("\n[FAILED] Target of <=5% fallback usage not met.")
    else:
        print("\n[PASSED] GPU image reliability target met. Ready for Phase 5.")

if __name__ == "__main__":
    run_benchmark()

