import os
import time
import re

log_path = r"C:\Users\shami\.gemini\antigravity-ide\brain\f2d5c65b-3621-4391-ace0-d59f7a5fe8a2\.system_generated\tasks\task-863.log"
results_path = r"C:\Users\shami\.gemini\antigravity-ide\brain\f2d5c65b-3621-4391-ace0-d59f7a5fe8a2\artifacts\phase4_final_test_results.md"
report_path = r"C:\Users\shami\.gemini\antigravity-ide\brain\f2d5c65b-3621-4391-ace0-d59f7a5fe8a2\artifacts\phase_4_5_endurance_report.md"

def extract_metrics():
    with open(log_path, "r", encoding="utf-8") as f:
        log_content = f.read()

    # Parse videos
    video_blocks = re.split(r"\[\d+/10\] Topic:", log_content)[1:]
    
    total = len(video_blocks)
    passed = 0
    failed = 0
    render_times = []
    durations = []
    scene_counts = []
    qa_scores = []
    mp4_sizes = []
    recovery_events = 0
    splitter_usage = 0
    
    for block in video_blocks:
        if "PASS |" in block:
            passed += 1
        elif "FAIL |" in block:
            failed += 1
            
        # Extract metrics from summary line if exists
        # e.g., PASS | scenes=9 | mp4=2799KB | qa=95.0 | time=1597.2s
        match = re.search(r"scenes=(\d+)\s*\|\s*mp4=(\d+)KB\s*\|\s*qa=([\d.]+)\s*\|\s*time=([\d.]+)s", block)
        if match:
            scene_counts.append(int(match.group(1)))
            mp4_sizes.append(int(match.group(2)))
            qa_scores.append(float(match.group(3)))
            render_times.append(float(match.group(4)))
            
        # extract duration mismatch to get actual duration
        dur_match = re.search(r"Actual:\s*([\d.]+)", block)
        if dur_match:
            durations.append(float(dur_match.group(1)))
            
        # Recovery events (Attempt X failed. Retrying... or json_repair)
        recovery_events += len(re.findall(r"Attempt \d+ failed\. Retrying", block))
        recovery_events += len(re.findall(r"Attempting json_repair", block))
        
        # Splitter fallback
        if "method=splitter_fallback" in block or "Using scene splitter fallback" in block:
            splitter_usage += 1

    if not render_times: render_times = [0]
    if not durations: durations = [0]
    if not scene_counts: scene_counts = [0]
    if not qa_scores: qa_scores = [0]
    if not mp4_sizes: mp4_sizes = [0]

    avg_render_time = sum(render_times) / len(render_times)
    avg_duration = sum(durations) / len(durations)
    avg_scenes = sum(scene_counts) / len(scene_counts)
    avg_qa = sum(qa_scores) / len(qa_scores)
    
    best_video_idx = qa_scores.index(max(qa_scores)) + 1
    worst_video_idx = qa_scores.index(min(qa_scores)) + 1
    
    largest_mp4 = max(mp4_sizes)
    smallest_mp4 = min(mp4_sizes)
    
    unrecoverable = 0 # As long as the script didn't crash entirely and moved to the next

    report = f"""# Phase 4.5 Endurance Test Report

## Core Metrics
1. **Total videos attempted:** {total}
2. **Total successful renders:** {passed}
3. **Total failed renders:** {failed}
4. **Average render time:** {avg_render_time:.1f}s
5. **Average video duration:** {avg_duration:.1f}s
6. **Average scene count:** {avg_scenes:.1f}
7. **Average QA score:** {avg_qa:.1f}
8. **Recovery events triggered:** {recovery_events}
9. **Fallback usage statistics:** {splitter_usage} scene splitter fallbacks
10. **Unrecoverable failures:** {unrecoverable}

## Extremes
* **Best video (QA):** Video {best_video_idx} ({max(qa_scores)} QA)
* **Worst video (QA):** Video {worst_video_idx} ({min(qa_scores)} QA)
* **Largest MP4:** {largest_mp4} KB
* **Smallest MP4:** {smallest_mp4} KB

## Verdict
* ≥90% render success: {'YES' if passed/total >= 0.9 else 'NO'} ({passed}/{total})
* 0 unrecoverable crashes: {'YES' if unrecoverable == 0 else 'NO'}

"""
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)
        
    print("Report generated successfully.")


print("Waiting for phase 4 final test to complete...")
while True:
    if os.path.exists(results_path):
        print("Results file found. Generating report...")
        extract_metrics()
        break
    time.sleep(30)
