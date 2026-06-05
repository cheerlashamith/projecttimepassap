import pytest
import uuid
from src.state_schema import new_state
from src.langgraph_builder import build_graph

def test_trend_intelligence_division():
    """
    Tests the Trend Intelligence extractors and Trend Judge node.
    We will interrupt the graph after the trend_judge to avoid running the full Creative Generation.
    """
    # Recompile graph with interrupt after trend_judge
    graph = build_graph()
    
    session_id = str(uuid.uuid4())
    state = new_state("AI Automation in 2026", [], 60, "engaging")
    state["session_id"] = session_id
    
    config = {"configurable": {"thread_id": session_id}}
    
    # We only want to test up to trend_judge, but the graph is linear.
    # Since we can't easily interrupt mid-execution without modifying the builder in this test,
    # we will rely on the unit testing of the extractors directly first, 
    # and then test the graph node manually.
    
    # Instead of running the full graph, let's just invoke the two nodes directly to save time and API calls.
    from src.divisions.intelligence_division import collect_trends
    from src.judges.trend_judge import trend_judge_node
    
    # 1. Collect Trends
    # To avoid scraping 100 things in a test, let's mock the extractors or just let them run.
    # Since yt-dlp and requests are real, this is a true integration test.
    # Let's limit the keywords to make it fast.
    state["mode"] = "AI Video Generation"
    state = collect_trends(state)
    
    assert "_raw_trends" in state
    raw_trends = state["_raw_trends"]
    assert len(raw_trends) > 0, "Should have extracted at least some trends"
    
    # 2. Trend Judge
    state = trend_judge_node(state)
    
    assert "top_opportunities" in state
    top_opps = state["top_opportunities"]
    
    assert len(top_opps) <= 5
    assert "_raw_trends" not in state # Should be cleaned up
    
    if len(top_opps) > 0:
        assert "trend_score" in top_opps[0]
        assert "confidence" in top_opps[0]
        
    # Check synopsis data is set
    assert state.get("synopsis_data") is not None
    assert "topic" in state["synopsis_data"]
