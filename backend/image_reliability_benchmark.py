import os
import time
import concurrent.futures
from src.utils.image_generator import generate_image

def run_benchmark():
    os.makedirs("tmp/avpmas_assets", exist_ok=True)
    total_images = 100 # 20 videos * 5 scenes
    
    print(f"Starting Real Image Reliability Benchmark ({total_images} images)...")
    
    results = []
    
    # Run with limited concurrency to respect free limits while being fast enough
    def generate_one(i):
        prompt = f"A cinematic visualization of the future of AI and technology, highly detailed, scene {i}"
        path = f"tmp/avpmas_assets/bench_img_{i}.jpg"
        source, latency = generate_image(prompt, path)
        return {"source": source, "latency": latency}
        
    start_bench = time.time()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        futures = {executor.submit(generate_one, i): i for i in range(total_images)}
        
        for count, future in enumerate(concurrent.futures.as_completed(futures), 1):
            res = future.result()
            results.append(res)
            if count % 10 == 0:
                print(f"Progress: {count}/{total_images} images generated.")
                
    total_time = time.time() - start_bench
                
    real_count = sum(1 for s in results if s["source"] != "pil_fallback")
    fallback_count = sum(1 for s in results if s["source"] == "pil_fallback")
    avg_latency = sum(s["latency"] for s in results) / total_images if total_images else 0
    
    real_pct = (real_count / total_images) * 100
    fallback_pct = (fallback_count / total_images) * 100
    
    print("\n--- BENCHMARK COMPLETE ---")
    print(f"Total Scenes: {total_images}")
    print(f"Real Images Generated: {real_count}")
    print(f"Fallback Images Generated: {fallback_count}")
    print(f"Average Generation Latency: {avg_latency:.2f}s")
    print(f"Real Image Success Rate: {real_pct:.1f}%")
    print(f"Fallback Percentage: {fallback_pct:.1f}%")
    
    if fallback_pct > 10:
        print("\n[FAILED] Target of <=10% fallback usage not met.")
    else:
        print("\n[PASSED] Image reliability target met. Ready for Phase 5.")

if __name__ == "__main__":
    run_benchmark()
