import sys
import os

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.langgraph_builder import build_graph
from src.state_schema import new_state

def verify_mode(state, mode_name):
    print(f"\n{'='*50}\nTesting {mode_name}\n{'='*50}")
    
    app = build_graph()
    
    # Configure graph config
    config = {"configurable": {"thread_id": f"smoke_test_{mode_name.replace(' ', '_').lower()}"}}
    
    try:
        final_state = app.invoke(state, config=config)
        
        print("\n--- Smoke Test Verification Results ---")
        
        if state.get("youtube_url"):
            print(f"URL Mode - Transcript Extracted: {bool(final_state.get('raw_transcript'))}")
            print(f"URL Mode - Synopsis Generated: {bool(final_state.get('synopsis_data'))}")
            print(f"URL Mode - Synopsis Topic: {final_state.get('synopsis_data', {}).get('topic')}")
        else:
            print(f"Autonomous Mode - Top Opportunities Extracted: {len(final_state.get('top_opportunities', []))}")
            if final_state.get('top_opportunities'):
                print(f"Autonomous Mode - Winning Trend: {final_state.get('top_opportunities')[0].get('title')}")
                
        print(f"Creative Division - Hooks Generated: {len(final_state.get('candidate_hooks', []))}")
        print(f"Creative Division - Scripts Generated: {len(final_state.get('candidate_scripts', []))}")
        print(f"Creative Division - Thumbnails Generated: {len(final_state.get('candidate_thumbnails', []))}")
        
        print(f"Judges - Winning Hook Selected: {bool(final_state.get('selected_hook'))}")
        print(f"Judges - Winning Script Selected: {bool(final_state.get('selected_script'))}")
        print(f"Judges - Winning Thumbnail Selected: {bool(final_state.get('selected_thumbnail'))}")
        
        if final_state.get('selected_hook') and final_state.get('selected_script') and final_state.get('selected_thumbnail'):
            print(f"\n[PASSED] {mode_name}")
        else:
            print(f"\n[FAILED] {mode_name} (Missing outputs)")
            
    except Exception as e:
        print(f"\n[FAILED] {mode_name} (Exception: {e})")
        raise e

if __name__ == "__main__":
    # Test URL Mode
    # Using a known, standard tech youtube URL
    url_state = new_state(mode="tech", youtube_urls=["https://www.youtube.com/watch?v=jNQXAC9IVRw"], duration=60, style="informative")
    verify_mode(url_state, "URL Remake Mode")
    
    # Test Autonomous Mode
    auto_state = new_state(mode="AI", youtube_urls=[], duration=60, style="energetic")
    verify_mode(auto_state, "Autonomous AI Mode")
