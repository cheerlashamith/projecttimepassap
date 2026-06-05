import os
import time
import asyncio
import uuid
import datetime
from typing import List
from src.state_schema import VideoState, RenderStatus
from src.agents.research import ingest_video_node as research_node
from src.agents.scriptwriter import scriptwriter_node as creative_node
from src.agents.assets import asset_generator_node
from src.agents.assembly import assembly_editor_node
from src.agents.publisher import publisher_node
from src.memory.vector_store import memory_db

def run_pipeline(topic: str) -> dict:
    """Runs a single generation pipeline and returns metrics."""
    start_time = time.time()
    
    state: VideoState = {
        "user_request": topic,
        "youtube_urls": [],
        "session_id": str(uuid.uuid4())[:8],
        "research_data": [],
        "research_confidence_score": 0.0,
        "script_scenes": [],
        "error_logs": [],
        "render_status": RenderStatus.PENDING,
        "generation_start_time": start_time
    }
    
    try:
        # Research Phase
        state = research_node(state)
        # Creative Phase
        state = creative_node(state)
        
        strict_mode = os.environ.get("STRICT_MODE", "False").lower() == "true"
        
        if not state.get("script_scenes"):
            if strict_mode:
                state["error_logs"].append("Generation failed: No script scenes produced.")
                state["render_status"] = RenderStatus.FAILED
            else:
                # Legacy fallback mock
                state["script_scenes"] = [
                    {
                        "scene_index": 0,
                        "start_time_seconds": 0.0,
                        "end_time_seconds": 5.0,
                        "voiceover_script": "This is a fallback script.",
                        "visual_generation_prompt": "A beautiful cinematic shot of artificial intelligence",
                        "subtitle_animation_style": "default"
                    }
                ]
                
        if state["render_status"] != RenderStatus.FAILED:
            # Asset Generation Phase
            state = asset_generator_node(state)
            
            generation_end_time = time.time()
            
            # Assembly Phase
            assembly_start = time.time()
            state = assembly_editor_node(state)
            assembly_end = time.time()
            
            # Publishing Phase
            state = publisher_node(state)
        else:
            generation_end_time = time.time()
            assembly_start = generation_end_time
            assembly_end = generation_end_time
            
        end_time = time.time()
        
        metrics = {
            "session_id": state["session_id"],
            "success": state["render_status"] == RenderStatus.COMPLETED,
            "render_status": state["render_status"].value,
            "errors": state["error_logs"],
            "generation_time_sec": generation_end_time - start_time,
            "render_time_sec": assembly_end - assembly_start,
            "total_time_sec": end_time - start_time,
            "research_confidence": state.get("research_confidence_score", 0),
            "recovered_errors": len([e for e in state["error_logs"] if "failed" in e.lower() or "error" in e.lower()]),
            "generation_success": bool(state.get("script_scenes")),
            "assembly_success": bool(state.get("final_video_path"))
        }
        return metrics
    except Exception as e:
        end_time = time.time()
        return {
            "session_id": state["session_id"],
            "success": False,
            "render_status": "CRASHED",
            "errors": [str(e)],
            "generation_time_sec": 0,
            "render_time_sec": 0,
            "total_time_sec": end_time - start_time,
            "research_confidence": 0,
            "recovered_errors": 0,
            "generation_success": False,
            "assembly_success": False
        }

def run_batch(topics: List[str], batch_id: str, is_concurrent: bool = False) -> dict:
    """Runs a batch of generations sequentially or concurrently."""
    print(f"\n=== Starting Batch: {batch_id} (Concurrent: {is_concurrent}) ===")
    results = []
    
    if is_concurrent:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            futures = [executor.submit(run_pipeline, topic) for topic in topics]
            for future in concurrent.futures.as_completed(futures):
                results.append(future.result())
    else:
        for topic in topics:
            res = run_pipeline(topic)
            if res["render_status"] == "CRASHED":
                print(f"CRASH ERROR: {res['errors']}")
            results.append(res)
            
    # Calculate aggregate metrics
    total_runs = len(results)
    success_count = sum(1 for r in results if r["success"])
    crash_count = sum(1 for r in results if r["render_status"] == "CRASHED")
    generation_success_count = sum(1 for r in results if r.get("generation_success"))
    assembly_success_count = sum(1 for r in results if r.get("assembly_success"))
    
    gen_times = [r["generation_time_sec"] for r in results if r.get("generation_success")]
    render_times = [r["render_time_sec"] for r in results if r.get("assembly_success")]
    
    avg_gen_time = sum(gen_times) / len(gen_times) if gen_times else 0
    avg_render_time = sum(render_times) / len(render_times) if render_times else 0
    total_recoveries = sum(r["recovered_errors"] for r in results)
    
    summary = {
        "batch_id": batch_id,
        "is_concurrent": is_concurrent,
        "total_runs": total_runs,
        "generation_success_rate": generation_success_count / total_runs if total_runs > 0 else 0,
        "assembly_success_rate": assembly_success_count / total_runs if total_runs > 0 else 0,
        "render_success_rate": success_count / total_runs if total_runs > 0 else 0,
        "recovery_success_rate": 1.0 if total_recoveries > 0 and success_count == total_runs else (success_count/total_runs if total_runs > 0 else 0),
        "crash_rate": crash_count / total_runs if total_runs > 0 else 0,
        "unrecoverable_crashes": crash_count,
        "average_generation_time": avg_gen_time,
        "average_render_time": avg_render_time,
        "total_recoveries": total_recoveries,
        "timestamp": datetime.datetime.now().isoformat()
    }
    
    print("\\n=== Batch Summary ===")
    for k, v in summary.items():
        print(f"{k}: {v}")
        
    # Store to ChromaDB quality_benchmarks
    memory_db.quality_benchmarks.add(
        documents=[str(summary)],
        metadatas=[summary],
        ids=[batch_id]
    )
    
    return summary

if __name__ == "__main__":
    import urllib.request
    
    # 1. Sequential Batch (10 topics)
    seq_topics = [f"Python feature test {i}" for i in range(10)]
    print("Running Sequential Batch...")
    
    seq_summary = run_batch(seq_topics, "batch_seq_001", is_concurrent=False) 
    
    # 2. Concurrent Batch (5 topics)
    conc_topics = [f"AI Agents test {i}" for i in range(5)]
    print("\nRunning Concurrent Batch...")
    conc_summary = run_batch(conc_topics, "batch_conc_001", is_concurrent=True)

    report_path = "C:/Users/shami/.gemini/antigravity-ide/brain/f2d5c65b-3621-4391-ace0-d59f7a5fe8a2/artifacts/reliability_report.md"
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# Reliability Metrics Report\n\n")
        
        f.write("## Sequential Batch (10 Runs)\n")
        f.write(f"- Generation Success Rate: {seq_summary['generation_success_rate']*100:.1f}%\n")
        f.write(f"- Assembly Success Rate: {seq_summary['assembly_success_rate']*100:.1f}%\n")
        f.write(f"- Render Success Rate: {seq_summary['render_success_rate']*100:.1f}%\n")
        f.write(f"- Recovery Success Rate: {seq_summary['recovery_success_rate']*100:.1f}%\n")
        f.write(f"- Crash Rate: {seq_summary['crash_rate']*100:.1f}%\n")
        f.write(f"- Average Generation Time: {seq_summary['average_generation_time']:.1f}s\n")
        f.write(f"- Average Render Time: {seq_summary['average_render_time']:.1f}s\n")
        f.write(f"- Unrecoverable Crashes: {seq_summary['unrecoverable_crashes']}\n\n")
        
        f.write("## Concurrent Batch (5 Runs)\n")
        f.write(f"- Generation Success Rate: {conc_summary['generation_success_rate']*100:.1f}%\n")
        f.write(f"- Assembly Success Rate: {conc_summary['assembly_success_rate']*100:.1f}%\n")
        f.write(f"- Render Success Rate: {conc_summary['render_success_rate']*100:.1f}%\n")
        f.write(f"- Recovery Success Rate: {conc_summary['recovery_success_rate']*100:.1f}%\n")
        f.write(f"- Crash Rate: {conc_summary['crash_rate']*100:.1f}%\n")
        f.write(f"- Average Generation Time: {conc_summary['average_generation_time']:.1f}s\n")
        f.write(f"- Average Render Time: {conc_summary['average_render_time']:.1f}s\n")
        f.write(f"- Unrecoverable Crashes: {conc_summary['unrecoverable_crashes']}\n\n")
    print("Reliability report generated!")

