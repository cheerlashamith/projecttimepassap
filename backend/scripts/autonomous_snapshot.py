import sys
import os
import json
import time

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.state_schema import new_state
from src.divisions.intelligence_division import collect_trends
from src.judges.trend_judge import trend_judge_node

def run_snapshot():
    print("Starting REAL Autonomous Mode Snapshot (NO MOCKS)...\n")
    state = new_state(mode="AI tools", youtube_urls=[], duration=60, style="informative")
    
    start_time = time.time()
    
    # 1. Intelligence Division
    print("Executing Intelligence Division (Extractors)...")
    state = collect_trends(state)
    
    raw_trends = state.get("_raw_trends", [])
    if not raw_trends and state.get("top_opportunities"):
        raw_trends = state.get("top_opportunities") # if node populates it differently
        
    print(f"\nTotal trends collected: {len(raw_trends)}")
    
    reddit_trends = [t for t in raw_trends if "reddit" in t.get("source", "").lower()]
    rss_trends = [t for t in raw_trends if "rss" in t.get("source", "").lower() or "hackernews" in t.get("source", "").lower()]
    yt_trends = [t for t in raw_trends if "youtube" in t.get("source", "").lower()]
    
    print(f"Reddit trends: {len(reddit_trends)}")
    print(f"RSS trends: {len(rss_trends)}")
    print(f"YouTube trends: {len(yt_trends)}")
    
    # Put them back since collect_trends_node might have returned _raw_trends
    state["_raw_trends"] = raw_trends
    
    # 2. Trend Judge
    print("\nExecuting Trend Judge (Real LLM via Ollama)...")
    state = trend_judge_node(state)
    
    # 3. Print Results
    top_ops = state.get('top_opportunities', [])
    print(f"\nTop {len(top_ops)} trends selected by Judge:")
    for i, top in enumerate(top_ops):
        print(f"\n--- Rank {i+1} ---")
        print(f"Title: {top.get('title')}")
        print(f"Source: {top.get('source')}")
        print(f"Trend Score: {top.get('trend_score', 'N/A')}")
        print(f"Confidence: {top.get('confidence', 'N/A')}")
    
    print(f"\nTotal time: {time.time() - start_time:.2f} seconds")

if __name__ == "__main__":
    run_snapshot()
