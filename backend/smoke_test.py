import time
import os
import uuid
import sys
from src.core.llm_provider import llm_client
from src.langgraph_builder import build_graph
from src.state_schema import new_state, RenderStatus
from src.core.observability import logger
from src.memory.vector_store import memory_db
from src.memory.relational_store import RelationalStore

def run_ollama_test():
    print("\n--- OLLAMA INFERENCE TEST ---")
    prompt = "Create a short video about AI automation"
    print(f"Prompt: {prompt}")
    
    start_time = time.time()
    try:
        # We explicitly set the primary model to what the user requested, just in case
        llm_client.primary_model = "qwen2.5:7b" # often tagged as qwen2.5 or qwen, fallback to gemma if needed
        # Actually the user explicitly asked to "Load qwen3:8b". Let's stick to their string:
        llm_client.primary_model = "qwen3:8b"
        
        print(f"Loading Model: {llm_client.primary_model}")
        output = llm_client.generate(prompt)
        latency = time.time() - start_time
        
        print(f"Model Name: {llm_client.primary_model}")
        print(f"Latency: {latency:.2f} seconds")
        print(f"Output Preview: {output[:150]}...")
    except Exception as e:
        print(f"Ollama failed (is the service running and model pulled?): {e}")

def run_workflow_test():
    print("\n--- WORKFLOW SMOKE TEST ---")
    session_id = str(uuid.uuid4())
    relational_db = RelationalStore()
    graph = build_graph()
    
    state = new_state("youtube", [], 60, "informative")
    state["session_id"] = session_id
    
    config = {"configurable": {"thread_id": session_id}}
    
    print("Initial State:", state["render_status"], state["active_division"])
    print("Executing Graph...")
    
    # Run graph
    try:
        # In Phase 1, the Graph interrupts before 'assets'. So it should run until then.
        result = graph.invoke(state, config=config)
        
        print(f"Workflow reached Render Status: {result.get('render_status')}")
        print(f"Active Division: {result.get('active_division')}")
        
        # Verify Memory System
        print("Storing test performance memory...")
        memory_db.store_performance(
            video_id="test_video_123", 
            prompt_used="AI automation test", 
            score=85.5, 
            metrics={"actual_ctr": 0.05, "actual_views": 100}
        )
        test_mem = memory_db.performance_memory.get(ids=["perf_test_video_123"])
        if test_mem and test_mem.get('ids'):
            print("Memory System stored and retrieved data successfully.")
        else:
            print("Memory System verification failed.")
            
    except Exception as e:
        print(f"Workflow execution failed: {e}")

if __name__ == "__main__":
    run_ollama_test()
    run_workflow_test()
