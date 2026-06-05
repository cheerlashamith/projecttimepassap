import os
import uuid
import json
from src.state_schema import new_state, RenderStatus
from src.langgraph_builder import build_graph
from src.agents.assets import asset_generator_node
from src.agents.assembly import assembly_editor_node
from src.agents.publisher import publisher_node

def run_integration_test(mode: str, urls: list):
    print(f"\n=============================================")
    print(f"RUNNING INTEGRATION TEST: {mode.upper()} MODE")
    print(f"URLs: {urls}")
    print(f"=============================================\n")
    
    session_id = str(uuid.uuid4())
    graph = build_graph()
    
    state = new_state(mode, urls, 15, "informative")
    state["session_id"] = session_id
    
    config = {"configurable": {"thread_id": session_id}}
    
    # 1. Run LangGraph to generate synopsis, candidates, and select them
    print("[TEST] Running Graph to generate candidates...")
    try:
        result = graph.invoke(state, config=config)
    except Exception as e:
        print(f"Graph execution failed: {e}")
        return
    
    print("[TEST] Graph finished. Checking for selected candidates...")
    
    # Mocking user selection and scene generation if not handled by graph
    if not result.get("script_scenes"):
        print("[TEST] Generating mock scenes from selected script...")
        script_content = "This is a test script for Phase 3."
        if result.get("selected_script") and isinstance(result["selected_script"], dict):
            script_content = result["selected_script"].get("content", script_content)
            
        result["script_scenes"] = [
            {
                "scene_index": 0,
                "start_time_seconds": 0.0,
                "end_time_seconds": 5.0,
                "voiceover_script": script_content[:50] + " part one.",
                "visual_generation_prompt": "A beautiful cinematic shot of artificial intelligence",
                "subtitle_animation_style": "default"
            },
            {
                "scene_index": 1,
                "start_time_seconds": 5.0,
                "end_time_seconds": 10.0,
                "voiceover_script": "This is part two of the script.",
                "visual_generation_prompt": "A futuristic city with flying cars",
                "subtitle_animation_style": "default"
            }
        ]
        
    if not result.get("seo_title"):
        result["seo_title"] = "Integration Test Video"
        result["seo_description"] = "Test description"
        result["seo_tags"] = ["test", "ai"]
        
    # 3. Phase 3A: Asset Generator
    print("[TEST] Running Asset Generator...")
    result = asset_generator_node(result)
    print(f"Asset Gen Status: {result.get('render_status')}")
    
    # 4. Phase 3B: Assembly Editor
    print("[TEST] Running Assembly Editor...")
    result = assembly_editor_node(result)
    print(f"Assembly Status: {result.get('render_status')}")
    
    # 5. Phase 3C: Publisher & Feedback Loop
    print("[TEST] Running Publisher & Feedback Loop...")
    result = publisher_node(result)
    print(f"Publish Status: {result.get('render_status')}")
    
    # Output Validation Results
    print("\n[TEST RESULTS]")
    print(f"Render Output Path: {result.get('final_video_path')}")
    print(f"Performance Metrics: {result.get('performance_metrics')}")
    print(f"Research Confidence Score: {result.get('research_confidence_score')}")
    if result.get("error_logs"):
        print(f"Errors encountered: {result['error_logs']}")
    
    # Dump execution trace
    trace_path = f"tmp/avpmas_output/trace_{session_id}.json"
    os.makedirs("tmp/avpmas_output", exist_ok=True)
    # Remove large objects for trace
    safe_result = {k: v for k, v in result.items() if k not in ['raw_transcript', 'transcripts']}
    with open(trace_path, "w") as f:
        json.dump(safe_result, f, default=str, indent=2)
    print(f"Execution trace saved to: {trace_path}")

if __name__ == "__main__":
    os.makedirs("tmp/avpmas_assets", exist_ok=True)
    os.makedirs("tmp/avpmas_output", exist_ok=True)
    
    # Run 1: Research Mode (1 URL)
    run_integration_test("research", ["https://youtube.com/watch?v=mock1"])
    
    # Run 2: Research Mode (Multiple URLs)
    run_integration_test("research", ["https://youtube.com/watch?v=mock1", "https://youtube.com/watch?v=mock2"])
    
    # Run 3: Autonomous Mode
    run_integration_test("autonomous", [])
