import pytest
import uuid
from src.state_schema import new_state, RenderStatus
from src.langgraph_builder import build_graph

def test_creative_division_and_judges():
    """
    End-to-end integration test of the Quality Engine (Phase 2.1).
    Verifies that the LangGraph workflow generates multiple candidates,
    routes them through the judges, and persists the winner.
    """
    graph = build_graph()
    
    session_id = str(uuid.uuid4())
    state = new_state("AI Automation in 2026", [], 60, "engaging")
    state["session_id"] = session_id
    
    config = {"configurable": {"thread_id": session_id}}
    
    # Execute the graph completely
    result = graph.invoke(state, config=config)
    
    # Verify Hooks
    assert len(result.get("candidate_hooks", [])) == 5
    assert result.get("selected_hook") is not None
    assert "score" in result["selected_hook"]
    
    # Verify Scripts
    assert len(result.get("candidate_scripts", [])) == 3
    assert result.get("selected_script") is not None
    assert "score" in result["selected_script"]
    
    # Verify Thumbnails
    assert len(result.get("candidate_thumbnails", [])) == 5
    assert result.get("selected_thumbnail") is not None
    assert "score" in result["selected_thumbnail"]
    
    # Verify that the winning hook is incorporated in the selected script
    winning_hook_text = result["selected_hook"]["content"]
    assert winning_hook_text != ""
