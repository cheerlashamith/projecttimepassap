import asyncio
from src.main import graph, active_processes
from src.state_schema import new_state

async def main():
    state = new_state("autonomous", [], 15, "energetic")
    config = {"configurable": {"thread_id": "test_session_123"}}
    
    print("Testing graph invocation...")
    try:
        # We invoke up to the interrupt (assets)
        result = graph.invoke(state, config=config)
        print("Graph reached state:", result.get("render_status", "unknown"))
        print("Generated scenes count:", len(result.get("script_scenes", [])))
        if result.get("error_logs"):
            print("Errors found:", result["error_logs"])
            
    except Exception as e:
        print(f"Failed pipeline test: {e}")

if __name__ == "__main__":
    asyncio.run(main())
